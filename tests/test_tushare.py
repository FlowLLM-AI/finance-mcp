"""Test local publication and real Job dispatch without a provider account."""

import asyncio
import csv
import threading
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from reme.app import FlowError

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.components.tushare import pro as tushare
from finance_mcp.components.tushare.api import API_REGISTRY, CATALOG
from finance_mcp.components.tushare.collection import batches, publication, schedule
from finance_mcp.components.tushare.collection.publication import validate
from finance_mcp.components.tushare.collection.realtime import LiveSession
from finance_mcp.components.tushare.fields import DAILY_FIELDS
from finance_mcp.components.tushare.pro import TusharePro
from finance_mcp.components.tushare.quality import minutes
from finance_mcp.components.tushare.quality.aliases import historical_codes
from finance_mcp.components.tushare.quality.minutes import grid, minute_gaps
from finance_mcp.steps.shared import collection
from finance_mcp.utils.dates import SHANGHAI
from finance_mcp.utils.files import atomic

from .scheduling import tick

DAY = "20240103"
CODE = "600000.SH"


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("FINANCE_MCP_TOKEN", raising=False)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    monkeypatch.setenv("TUSHARE_RPM", "60000")
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as instance:
        yield instance


def page(fields, row, more=False):
    return {"code": 0, "data": {"fields": list(fields), "items": [row], "has_more": more}}


async def test_component_isolation(client, tmp_path, monkeypatch):
    monkeypatch.setattr(tushare, "time", SimpleNamespace(time=lambda: 100.0))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    monkeypatch.setenv("TUSHARE_RPM", "60")
    async with FinanceMcpApp(workspace={"root": str(tmp_path / "other")}) as other:
        second = await other.component("tushare")
        assert second.store.root != client.store.root
        await client.query("daily", {})
        await client.query("rt_k", {})
        await second.query("daily", {})
        assert client._claim("test", "daily", 1) == 0
        assert client._claim("test", "daily", 1) == 1
        assert second._claim("test", "daily", 1) == 0


async def test_borrowed_tushare_shares_quota_but_not_partitions(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")

    async def request(*args, before_attempt, **kwargs):
        await before_attempt()
        return page(DAILY_FIELDS, [CODE, DAY, *range(len(DAILY_FIELDS) - 2)])

    monkeypatch.setattr(tushare, "request", request)
    async with TusharePro() as unbound:
        with pytest.raises(FlowError, match="store=Market"):
            await unbound.query("daily", {})

    account = Market(tmp_path / "account")
    async with TusharePro(store=account) as provider:
        borrowed = {"tushare": {"default": provider}}
        query = {"dataset": "daily", "partition": DAY}
        workspace = {"root": str(tmp_path / "first"), "resource_dir": "feeds"}
        async with FinanceMcpApp(workspace=workspace, borrowed=borrowed) as first:
            assert (await first.call("tushare_download", datasets=["daily"], day=DAY)).success
            assert (await first.call("tushare_read", **query)).success
            assert (await first.call("tushare_coverage", **query)).answer["complete"]
        async with FinanceMcpApp(workspace={"root": str(tmp_path / "second")}, borrowed=borrowed) as second:
            result = await second.call("tushare_read", **query)
            assert result.metadata["error"]["code"] == "not_found"
        assert provider.app is None
        assert provider.is_started
    archive = tmp_path / "first/feeds/tushare"
    assert Market(archive).info("daily", DAY)
    assert account.info("daily", DAY) is None
    assert (account.root / ".quota").is_dir()
    assert not (archive / ".quota").exists()
    assert not (tmp_path / "resource").exists()


async def test_catalog_and_permissions(app, monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(tushare, "request", provider)
    assert not app.registry.backends("task")
    public = {name: job for name, job in app.config.jobs.items() if job.expose}
    assert "tushare_catalog" in public
    assert not {"tushare_download", "tushare_read", "tushare_realtime", "tushare_coverage"} & public.keys()
    assert API_REGISTRY.keys() <= CATALOG.keys()
    assert all(name not in CATALOG for name in ["p_save", "p_delete", "pro_bar"])
    for req in [
        {"datasets": ["daily", "../x"]},
        {"datasets": ["daily", "pro_bar"]},
        {"datasets": ["daily"], "params": {"token": "secret"}},
        {"datasets": ["rt_k"]},
    ]:
        assert not (await app.call("tushare_download", **req)).success
    provider.assert_not_called()


async def test_download_and_pin(app, monkeypatch, tmp_path):
    row = [CODE, DAY, *range(len(DAILY_FIELDS) - 2)]
    provider = AsyncMock(return_value=page(DAILY_FIELDS, row))
    monkeypatch.setattr(tushare, "request", provider)

    async def collect():
        response = await app.call("tushare_download", datasets=["daily"], day=DAY)
        assert response.success, response
        return response.answer[0]

    assert (await collect())["changed"]
    assert not (await collect())["changed"]
    pinned = Market(tmp_path / "resource/tushare").snapshot(["daily"])
    provider.return_value = page(DAILY_FIELDS, [*row[:2], 999, *row[3:]])
    assert (await collect())["changed"]
    assert pinned.table("daily", DAY)["open"][0] == 0
    args = {"dataset": "daily", "partition": DAY}
    assert (await app.call("tushare_read", **args, columns=["open"])).answer["rows"] == [{"open": 999}]
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    pinned.path("daily", DAY).write_bytes(b"broken")
    with pytest.raises(ValueError, match="Corrupt"):
        pinned.path("daily", DAY)


async def test_short_page_and_permission_failure(app, monkeypatch, tmp_path):
    fields = ["ts_code", "start_date", "ann_date", "end_date", "name", "change_reason"]
    first = page(fields, [CODE, DAY, DAY, None, "test", "rename"], True)
    provider = AsyncMock(side_effect=[first, {"code": -2001}])
    monkeypatch.setattr(tushare, "request", provider)
    response = await app.call("tushare_download", datasets=["namechange"], day=DAY)
    assert not response.success
    assert response.metadata["failures"][0]["dataset"] == "namechange"
    assert provider.call_args.kwargs["json"]["params"] == {"offset": 0, "limit": 1800}
    assert Market(tmp_path / "resource/tushare").info("namechange") is None


def namechange_page(rows, *, more=False):
    items = [[code, day, DAY, None, "test", "rename"] for code, day in rows]
    return {
        "code": 0,
        "data": {"fields": list(API_REGISTRY["namechange"].sort_fields), "items": items, "has_more": more},
    }


async def test_namechange_keeps_whole_dates_when_ties_move(app, client, monkeypatch):
    # The first page ends inside a large date. The provider reorders its rows on every request.
    latest = [("A", "20240104")]
    group = [(str(i), DAY) for i in range(1289)]
    older = [(str(i), "20240102") for i in range(600)]
    provider = AsyncMock(
        side_effect=[
            namechange_page(latest + group[:899], more=True),
            namechange_page(group[-900:], more=True),
            namechange_page(group[::-1] + older[:511], more=True),
            namechange_page(older[::-1]),
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    response = await app.call("tushare_download", datasets=["namechange"])
    assert response.success
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"offset": 0, "limit": 900},
        {"offset": 1, "limit": 900},
        {"offset": 1, "limit": 1800},
        {"offset": 1290, "limit": 900},
    ]
    saved = pd.read_parquet(client.store.file("namechange"))
    assert sorted(saved[["ts_code", "start_date"]].itertuples(index=False, name=None)) == sorted(
        latest + group + older
    )


@pytest.mark.parametrize(
    "second",
    [
        [],
        [("B", "20240101")],
        [("C", "20240102")],
        [("B", "20240102"), ("C", DAY)],
        [("C", "20240102"), ("C", "20240102")],
        [("B", "20240102"), ("C", "20230229")],
    ],
)
async def test_bad_namechange_boundary_preserves_current_version(app, client, monkeypatch, second):
    provider = AsyncMock(
        side_effect=[
            namechange_page([("old", DAY)]),
            namechange_page([("A", DAY), ("B", "20240102")], more=True),
            namechange_page(second),
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    assert (await app.call("tushare_download", datasets=["namechange"])).success
    before = client.store.info("namechange")
    assert not (await app.call("tushare_download", datasets=["namechange"])).success
    assert client.store.info("namechange") == before
    assert (await app.call("tushare_coverage", dataset="namechange")).answer["complete"]


async def test_namechange_limits_growth_and_preserves_filters(client, monkeypatch):
    provider = AsyncMock(return_value=namechange_page([(CODE, DAY)], more=True))
    monkeypatch.setattr(tushare, "request", provider)
    with pytest.raises(ValueError, match="complete namechange date"):
        await client.fetch("namechange", {"ts_code": CODE})
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"ts_code": CODE, "offset": 0, "limit": size} for size in (900, 1800, 3600)
    ]


async def test_catalog_matches_request_dates_and_endpoints(app, client, monkeypatch):
    catalog = (await app.call("tushare_catalog")).answer
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    for name in ("index_daily", "index_dailybasic", "index_global"):
        assert "date" not in catalog[name]
        await app.call("tushare_download", datasets=[name], day=DAY)
        assert "trade_date" not in provider.call_args.args[1]
    assert catalog["fina_indicator_vip"]["date"] == "ann_date"
    await app.call("tushare_download", datasets=["fina_indicator_vip"], day=DAY)
    provider.assert_awaited()
    assert provider.call_args.args[1] == {"ann_date": DAY}
    assert catalog["etf_auction"]["endpoint"] == "stk_auction"
    assert catalog["stk_mins_1min"]["endpoint"] == "stk_mins"


def test_catalog_and_csv_agree_on_automatic_pagination():
    with (Path(__file__).parents[1] / "docs/data/tushare.csv").open(encoding="utf-8") as stream:
        listed = {row["API"] for row in csv.DictReader(stream) if row["当前自动分页"] == "是"}
    assert listed == {name for name, meta in CATALOG.items() if meta.get("pages")}
    assert len(listed) == 25
    assert listed - API_REGISTRY.keys() == {"fund_manager"}
    for name in listed:
        assert not {"offset", "limit"}.intersection(CATALOG[name]["params"])


@pytest.mark.parametrize("name", ["bak_daily", "fund_adj", "fund_manager"])
async def test_pagination_verifies_boundary_and_keeps_filters(client, monkeypatch, name):
    fields = ["ts_code", "trade_date", "adj_factor", "discount_rate"]
    rows = [[str(i), DAY, 1, None] for i in range(1001)]
    first = {"code": 0, "data": {"fields": fields, "items": rows[:1000]}}
    last = {"code": 0, "data": {"fields": fields, "items": rows[999:]}}
    provider = AsyncMock(side_effect=[first, last])
    monkeypatch.setattr(tushare, "request", provider)
    params = {"ann_date" if name == "fund_manager" else "trade_date": DAY}
    frame = await client.fetch(name, params)
    assert frame.ts_code.tolist() == [row[0] for row in rows]
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        dict(params, offset=0, limit=1000),
        dict(params, offset=999, limit=1000),
    ]


@pytest.mark.parametrize("second", [[], [["B"]], [["C"]], [["A"], ["B"]], [["B", "extra"]]])
async def test_incomplete_pages_do_not_replace_a_partition(app, client, monkeypatch, second):
    first = {"fields": ["ts_code"], "items": [["A"], ["B"]], "has_more": True}
    provider = AsyncMock(
        side_effect=[
            page(["ts_code", "trade_date"], [CODE, DAY]),
            {"code": 0, "data": first},
            {"code": 0, "data": dict(first, items=second, has_more=False)},
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    args = {"datasets": ["bak_daily"], "day": DAY}
    assert (await app.call("tushare_download", **args)).success
    before = client.store.info("bak_daily", DAY)
    result = await app.call("tushare_download", **args)
    assert not result.success
    assert "page" in result.metadata["failures"][0]["error"]
    assert client.store.info("bak_daily", DAY) == before


async def test_identical_us_listings_and_conflicting_quotes(app, client, monkeypatch):
    row = ["ABC", "Company", None, None]
    listings = {
        "fields": ["ts_code", "name", "list_date", "delist_date"],
        "items": [row, row, ["ABC", "Other", DAY, None]],
    }
    quotes = {
        "fields": ["ts_code", "trade_date", "exchange", "cum_adjfactor"],
        "items": [["ABC", DAY, "NYS", value] for value in (1, 0.95)],
    }
    provider = AsyncMock(side_effect=[{"code": 0, "data": data} for data in (listings, quotes)])
    monkeypatch.setattr(tushare, "request", provider)
    assert (await app.call("tushare_download", datasets=["us_basic"])).success
    assert len(pd.read_parquet(client.store.file("us_basic"))) == 2
    result = await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)
    assert result.success
    info = result.answer[0]
    assert info["status"] == "conflicted"
    assert (info["rows"], info["duplicates_removed"], info["conflict_keys"]) == (2, 0, 1)
    assert info["conflict_codes"] == ["ABC"]
    args = {"dataset": "us_adjfactor", "partition": DAY}
    coverage = (await app.call("tushare_coverage", **args)).answer
    assert not coverage["complete"]
    assert coverage["partition"]["status"] == "conflicted"
    assert not (await app.call("tushare_read", **args)).success
    raw = await app.call("tushare_read", **args, allow_conflicts=True)
    assert [r["cum_adjfactor"] for r in raw.answer["rows"]] == [0.95, 1]
    with pytest.raises(ValueError, match="Conflicting records"):
        client.store.snapshot(["us_adjfactor"])
    pinned = client.store.snapshot(["us_adjfactor"], allow_conflicts=True)
    assert pinned.table("us_adjfactor", DAY).height == 2

    # Different upstream order alone must never create a backup.
    reversed_quotes = dict(quotes, items=list(reversed(quotes["items"])))
    corrected = dict(quotes, items=quotes["items"][:1])
    provider.side_effect = [{"code": 0, "data": data} for data in (reversed_quotes, corrected)]
    again = await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)
    assert not again.answer[0]["changed"]
    assert not list(client.store.file("us_adjfactor", DAY).parent.glob("*.before-*"))
    assert (await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)).success
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).success
    assert pinned.table("us_adjfactor", DAY).height == 2


def test_offline_duplicates_keep_only_original_maximal_rows():
    data = pd.DataFrame(
        [
            ["A", DAY, 7, None],
            ["A", DAY, 7, 2],
            ["A", DAY, 7, 2],
            ["B", DAY, None, 3],
            ["B", DAY, 5, None],
            ["C", DAY, 5, 2],
            ["C", DAY, 6, 2],
        ],
        columns=["ts_code", "trade_date", "open", "close"],
    )
    details = {}
    frame = validate(data, API_REGISTRY["daily"], details=details)
    assert details == {
        "status": "conflicted",
        "duplicates_removed": 2,
        "conflict_keys": 2,
        "conflict_codes": ["B", "C"],
    }
    assert frame.ts_code.tolist() == ["A", "B", "B", "C", "C"]
    assert frame.iloc[0].close == 2
    assert frame[frame.ts_code == "B"].isna().sum().sum() == 2
    assert len(validate(data, None)) == 6


def test_duplicate_minutes_stay_strict():
    frame = pd.DataFrame({"ts_code": [CODE] * 2, "trade_time": [DAY] * 2, "freq": ["1min"] * 2})
    with pytest.raises(ValueError, match="Duplicate records"):
        validate(frame, API_REGISTRY["stk_mins"], details={})


async def test_one_row_page_still_advances(client, monkeypatch):
    provider = AsyncMock(side_effect=[page(["ts_code"], ["A"], True), page(["ts_code"], ["B"])])
    monkeypatch.setattr(tushare, "request", provider)
    frame = await client.query("us_daily", {}, paginated=True)
    assert frame.ts_code.tolist() == ["A", "B"]
    assert provider.call_args.kwargs["json"]["params"] == {"offset": 1, "limit": 1000}


async def test_cyclic_pages_stop_even_when_each_boundary_matches(client, monkeypatch):
    first = {"fields": ["ts_code"], "items": [["A"], ["B"]], "has_more": True}
    second = dict(first, items=[["B"], ["A"]])
    provider = AsyncMock(side_effect=[{"code": 0, "data": data} for data in (first, second, first)])
    monkeypatch.setattr(tushare, "request", provider)
    with pytest.raises(ValueError, match="Repeated page"):
        await client.query("us_daily", {}, paginated=True)
    assert provider.await_count == 3


@pytest.mark.parametrize("row", [[CODE], [CODE, DAY]])
async def test_malformed_single_page_never_publishes(app, client, monkeypatch, row):
    fields = ["ts_code", "trade_date" if len(row) == 1 else "ts_code"]
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(fields, row)))
    result = await app.call("tushare_download", datasets=["daily_basic"], day=DAY)
    assert not result.success
    assert "Malformed Tushare page" in result.metadata["failures"][0]["error"]
    assert client.store.info("daily_basic", DAY) is None


async def test_stock_basic_includes_unlisted(app, client, monkeypatch):
    name = "stock_basic"
    fields = API_REGISTRY[name].request_fields
    listed = pd.DataFrame([{"ts_code": CODE, "list_status": "L", "list_date": DAY}], columns=fields)
    unlisted = pd.DataFrame([{"ts_code": "600001.SH", "list_status": "UN"}], columns=fields)
    provider = AsyncMock(side_effect=[listed, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), unlisted])
    monkeypatch.setattr(client, "query", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert [req.args[1]["list_status"] for req in provider.await_args_list] == ["L", "D", "P", "G", "UN"]
    table = client.store.snapshot([name]).table(name)
    assert table.select("list_status", "list_date").rows() == [("L", DAY), ("UN", None)]

    provider.reset_mock()
    provider.side_effect = [unlisted]
    result = await app.call("tushare_download", datasets=[name], params={"list_status": "UN"})
    assert result.success, result
    provider.assert_awaited_once_with(name, {"list_status": "UN"}, fields, paginated=False, guard=None)
    assert client.store.snapshot([name]).table(name).height == 2

    provider.side_effect = [pd.DataFrame(), unlisted]
    result = await app.call("tushare_download", datasets=[name])
    assert not result.success
    assert "Missing required group" in result.metadata["failures"][0]["error"]
    assert client.store.snapshot([name]).table(name).equals(table)


@pytest.mark.parametrize("name", ["index_classify", "index_member_all"])
async def test_incomplete_industry_groups_fail_before_publication(client, monkeypatch, name):
    fields = dict.fromkeys(API_REGISTRY[name].request_fields, "x")
    provider = AsyncMock(side_effect=[pd.DataFrame([fields | {"index_code": "test"}]), pd.DataFrame()])
    monkeypatch.setattr(client, "query", provider)
    with pytest.raises(ValueError, match="Missing required group"):
        await client.fetch(name, {})


async def test_index_codes_from_plugin_and_workspace(client, tmp_path, monkeypatch):
    original_codes = client.index_codes.copy()
    assert original_codes.keys() == {"a_index", "global"}
    codes = {"a_index": ["000016.SH", "000688.SH", "000016.SH"], "global": ["HSI"]}
    components = {"tushare": {"finance-tushare.default": {"settings": {"index_codes": codes}}}}
    async with FinanceMcpApp(workspace={"root": str(tmp_path / "custom")}, components=components) as service:
        custom = await service.graph.get("tushare", "default")
        assert custom.index_codes["a_index"] == ("000016.SH", "000688.SH")
        assert custom.index_codes["global"] == ("HSI",)
        assert client.index_codes == original_codes
        provider = AsyncMock(return_value=pd.DataFrame())
        monkeypatch.setattr(custom, "query", provider)
        for name in ("index_daily", "index_dailybasic", "index_global", "index_weight"):
            result = await service.call("tushare_download", datasets=[name], day=DAY)
            assert result.success, result
            expected = ["HSI"] if name == "index_global" else ["000016.SH", "000688.SH"]
            assert result.answer[0]["empty_codes"] == expected
            assert provider.await_count == len(expected)
            for request, code in zip(provider.await_args_list, expected, strict=True):
                params = (
                    {"index_code": code, "trade_date": DAY} if name == "index_weight" else {"ts_code": code}
                )
                assert request.args[:2] == (name, params)
                assert request.kwargs["paginated"] == (name != "index_weight")
            provider.reset_mock()


async def test_index_empty_codes_and_explicit_override(app, client, monkeypatch):
    name = "index_dailybasic"
    codes = ("000300.SH", "000906.SH")
    monkeypatch.setitem(client.index_codes, "a_index", codes)
    frames = [pd.DataFrame({"ts_code": [code], "trade_date": [DAY]}) for code in codes[:-1]]
    provider = AsyncMock(side_effect=[*frames, pd.DataFrame()])
    monkeypatch.setattr(client, "query", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success
    assert result.answer[0]["empty_codes"] == [codes[-1]]
    assert result.answer[0]["rows"] == len(codes) - 1
    original = client.store.info(name)
    provider.reset_mock()
    provider.side_effect = [pd.DataFrame({"ts_code": ["000016.SH"], "trade_date": [DAY]})]
    result = await app.call("tushare_download", datasets=[name], params={"ts_code": "000016.SH"})
    assert result.success
    assert "empty_codes" not in result.answer[0]
    provider.assert_awaited_once_with(name, {"ts_code": "000016.SH"}, (), paginated=True, guard=None)
    assert client.store.info(name) == original


@pytest.mark.parametrize(
    "groups", [{"a_index": []}, {"global": "SPX"}, {"a_index": ["  "]}, {"other": ["A"]}]
)
def test_invalid_index_codes(groups):
    with pytest.raises(ValueError, match="index_codes"):
        TusharePro(settings={"index_codes": groups})


@pytest.mark.parametrize(("freq", "size"), [("1min", 241), ("5min", 49), ("15min", 17)])
def test_exact_grid(freq, size):
    points = sorted(grid(DAY, freq))
    assert len(points) == size
    frame = pd.DataFrame(
        {
            "ts_code": CODE,
            "freq": freq,
            "trade_time": points,
            "open": 1,
            "high": 1,
            "low": 1,
            "close": 1,
            "vol": 0,
            "amount": 0,
        }
    )
    assert not minute_gaps(frame, DAY, freq, [CODE])
    frame.loc[1, "trade_time"] = points[0]
    assert minute_gaps(frame, DAY, freq, [CODE]) == [CODE]


@pytest.mark.parametrize(("market", "prefix"), [("a_stock", "rt"), ("a_etf", "rt_etf")])
def test_live_archive_isolates_minutes_repairs_and_queries(tmp_path, market, prefix):
    store = Market(tmp_path)
    root = tmp_path / market / "realtime" / DAY
    paths = {
        f"{prefix}_min_0930": root / f"{prefix}_min/0930.parquet",
        f"{prefix}_min_0945": root / f"{prefix}_min/0945.parquet",
        f"{prefix}_min_daily_0945": root / f"{prefix}_min_daily/0945.parquet",
        f"{prefix}_k": tmp_path / "queries" / f"{prefix}_k" / f"{DAY}.parquet",
        f"{prefix}_min": tmp_path / "queries" / f"{prefix}_min" / f"{DAY}.parquet",
    }
    for name in paths:
        store.publish(name, DAY, pd.DataFrame({"origin": [name]}))
    pinned = store.snapshot(list(paths))
    for name, path in paths.items():
        assert pinned.path(name, DAY) == path
        assert pinned.table(name, DAY)["origin"].to_list() == [name]


@pytest.mark.parametrize(("api", "mode"), [("rt_min", "feed"), ("rt_min_daily", "repair")])
def test_live_partition_requires_its_published_path(tmp_path, api, mode):
    store = Market(tmp_path)
    dataset = f"{api}_0945"
    store.publish(dataset, DAY, pd.DataFrame({"value": [1]}))
    snapshot = store.snapshot([dataset])
    misplaced = tmp_path / "a_stock" / "realtime" / DAY / mode / "1min/0945_data.parquet"
    misplaced.parent.mkdir(parents=True)
    store.file(dataset, DAY).rename(misplaced)
    with pytest.raises(ValueError, match="Corrupt"):
        snapshot.path(dataset, DAY)


@pytest.mark.parametrize("api", ["rt_k", "rt_etf_k"])
async def test_daily_quotes_have_no_scheduled_window(app, client, api):
    dataset = f"{api}_0930"
    # A stale state entry must not make a window available through the daily quote API.
    atomic(client.store.state(dataset, DAY) / "info.json", {"revision": "unused"})
    for job in ("tushare_read", "tushare_coverage"):
        result = await app.call(job, dataset=dataset, partition=DAY)
        assert not result.success
        assert result.metadata["error"]["code"] == "not_found"


@pytest.mark.parametrize("view", ["combined", "traded"])
@pytest.mark.parametrize(("api", "empty"), [("rt_min", False), ("rt_etf_min", True)])
async def test_live_views_require_the_frozen_roster(app, client, api, view, empty):
    if empty:
        atomic(client.store.state(api, DAY) / "universe.json", [])
    args = {"dataset": f"{api}_0930", "partition": DAY}
    bars = pd.DataFrame([{"ts_code": CODE, "slot": "0930", "vol": 1}])
    client.store.publish(args["dataset"], DAY, bars, missing=[])
    assert (await app.call("tushare_read", **args)).answer["rows"] == bars.to_dict("records")
    coverage = await app.call("tushare_coverage", **args, view=view)
    assert coverage.answer == {"complete": False, "partition": None}
    result = await app.call("tushare_read", **args, view=view)
    assert not result.success
    assert result.metadata["error"]["code"] == "not_found"


async def test_live_window(app, client, monkeypatch):
    store = client.store
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame({"ts_code": [CODE, "800000.BJ", "600001.SH"], "list_status": ["L", "L", "UN"]}),
    )
    row = {"ts_code": CODE, "trade_time": "2024-01-03 09:45:00", "close": 11.0, "amount": 100.0, "vol": 10.0}
    row.update(open=11, high=11, low=11)
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    session = LiveSession(client, client.store, "a_stock", DAY)
    deadline = datetime(2024, 1, 3, 9, 45, 57, tzinfo=SHANGHAI)
    monkeypatch.setattr(
        "finance_mcp.components.tushare.collection.realtime.datetime",
        SimpleNamespace(now=lambda tz: datetime(2024, 1, 3, 9, 45, 1, tzinfo=tz)),
    )
    assert (await session.poll("rt_min", "0945", [CODE], deadline))[0]["dataset"] == "rt_min_0945"
    assert not await session.poll("rt_min", "0945", [CODE], deadline)
    provider.assert_awaited_once_with(
        "rt_min", {"ts_code": CODE, "freq": "1MIN"}, API_REGISTRY["rt_min"].request_fields
    )
    args = {"dataset": "rt_min_0945", "partition": DAY}
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).answer["rows"][0]["ts_code"] == CODE
    assert not (await app.call("tushare_read", dataset="rt_1200", partition=DAY)).success
    assert not (await app.call("tushare_realtime", datasets=["rt_min_0945"])).success


async def test_scheduled_step(tmp_path, monkeypatch):
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    provider = AsyncMock(
        return_value=pd.DataFrame(
            {"ts_code": [CODE], "trade_date": [DAY], "down_limit": [9.0], "up_limit": [11.0]}
        )
    )
    config = {
        "finance-tushare.tushare_open_cron": {
            "enabled": True,
            "steps": [
                {
                    "backend": "scheduled_tushare_download",
                    "refs": {"tushare": "default"},
                    "settings": {"batch": {"datasets": ["stk_limit"], "day": DAY}},
                }
            ],
        }
    }
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, jobs=config) as service:
        client = await service.graph.get("tushare", "default")
        monkeypatch.setattr(client, "query", provider)
        manager = service.job_manager
        result = await tick(manager, "tushare_open_cron", "scheduled")
        assert result.success, result
        assert Market(tmp_path / "resource/tushare").info("stk_limit", DAY)
        manual = await service.call("tushare_download", datasets=["stk_limit"], day=DAY)
        assert manual.success
        assert provider.await_count == 2


async def test_mainland_markets_share_the_trading_calendar(app, client, monkeypatch):
    assert {spec.market for spec in API_REGISTRY.values()} == {
        "a_stock",
        "a_etf",
        "a_index",
        "hk",
        "us",
        "global",
    }
    names = ["daily", "fund_daily", "index_weight", "sw_daily", "stk_mins", "etf_mins"]
    assert [API_REGISTRY[name].market for name in names] == [
        "a_stock",
        "a_etf",
        "a_index",
        "a_index",
        "a_stock",
        "a_etf",
    ]
    calendar = pd.DataFrame({"cal_date": [DAY], "exchange": ["SSE"], "is_open": [0]})
    client.store.publish("trade_cal", "static", calendar)
    provider = AsyncMock()
    monkeypatch.setattr(client, "query", provider)
    result = await app.call("tushare_download", datasets=names, day=DAY)
    assert result.success
    assert [item["status"] for item in result.answer] == ["closed"] * (len(names) + 2)
    assert [item["dataset"] for item in result.answer[-4:]] == [
        "stk_mins_5min",
        "stk_mins_15min",
        "etf_mins_5min",
        "etf_mins_15min",
    ]
    provider.assert_not_called()


async def test_financial_indicators_on_closed_announcement_day(app, client, monkeypatch):
    name = "fina_indicator_vip"
    day = "20261031"
    calendar = pd.DataFrame({"cal_date": [day], "exchange": ["SSE"], "is_open": [0]})
    client.store.publish("trade_cal", "static", calendar)
    fields = API_REGISTRY[name].request_fields
    values = {
        "ts_code": CODE,
        "ann_date": day,
        "end_date": "20260930",
        "update_flag": "1",
        "investincome_of_ebt": 0.2,
        "q_investincome_to_ebt": 0.3,
    }
    assert "q_investincome_of_ebt" not in fields
    provider = AsyncMock(return_value=page(fields, [values.get(field) for field in fields]))
    monkeypatch.setattr(tushare, "request", provider)
    result = await app.call("tushare_download", datasets=[name], day=day)
    assert result.success, result
    assert provider.call_args.kwargs["json"]["params"] == {"ann_date": day}
    table = client.store.snapshot([name]).table(name, day)
    assert table.select("investincome_of_ebt", "q_investincome_to_ebt").rows() == [(0.2, 0.3)]


@pytest.fixture
def check_workers(monkeypatch):
    """Check actual thread affinity without relying on wall-clock thresholds."""
    loop_thread = threading.get_ident()
    pending = set()
    blocked = set()

    def watch(owner, name):
        original = getattr(owner, name)
        pending.add(name)

        @wraps(original)
        def checked(*args, **kwargs):
            pending.discard(name)
            if threading.get_ident() == loop_thread:
                blocked.add(name)
            return original(*args, **kwargs)

        monkeypatch.setattr(owner, name, checked)

    def register(*methods):
        for owner, name in methods:
            watch(owner, name)

    yield register
    assert not blocked, f"Blocking work on the event loop: {blocked}"
    assert not pending, f"Untested operations: {pending}"


def _daily_quote(code, day):
    return {
        "ts_code": code,
        "trade_date": day,
        "open": 10,
        "high": 12,
        "low": 9,
        "close": 11,
        "vol": 123,
        "amount": 135,
    }


@pytest.mark.parametrize(
    ("new", "old", "last", "start"),
    [
        ("302132.SZ", "300114.SZ", "20250214", "20250217"),
        ("001914.SZ", "000043.SZ", "20191213", "20191216"),
        ("001872.SZ", "000022.SZ", "20181220", "20181226"),
        ("601360.SH", "601313.SH", "20180214", "20180228"),
        ("601607.SH", "600849.SH", "20100203", "20100305"),
    ],
)
def test_stock_alias_trading_dates(new, old, last, start):
    import polars as pl

    rows = [_daily_quote(code, last) for code in (new, old)]
    both = {new, old}
    assert historical_codes(pl.DataFrame(rows), last, both, fund=False) == {old}
    current = pl.DataFrame([_daily_quote(c, start) for c in both])
    assert historical_codes(current, start, both, fund=False) == both
    assert historical_codes(pl.DataFrame(rows[:1]), last, {new}, fund=False) == {old}
    assert historical_codes(pl.DataFrame(rows[1:]), last, {old}, fund=False) == {old}
    assert historical_codes(pl.DataFrame([*rows, rows[0]]), last, both, fund=False) == both


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "vol", "amount", "trade_date"])
def test_stock_alias_requires_complete_identical_daily_values(field):
    import polars as pl

    new = _daily_quote("302132.SZ", DAY)
    old = _daily_quote("300114.SZ", DAY)
    codes = {new["ts_code"], old["ts_code"]}
    different = pl.DataFrame([new, old | {field: "20240102" if field == "trade_date" else 7}])
    assert historical_codes(different, DAY, codes, fund=False) == codes
    frame = pl.DataFrame([new, old])
    assert historical_codes(frame.drop(field), DAY, codes, fund=False) == codes
    for value in (None, float("nan"), float("inf"), -1):
        bad = frame.with_columns(pl.lit(value).alias(field))
        assert historical_codes(bad, DAY, codes, fund=False) == codes


async def test_historical_minute_aliases_and_incomplete_retry(app, client, monkeypatch):
    day = "20250214"
    new, old = "302132.SZ", "300114.SZ"
    store = client.store
    source = pd.DataFrame([_daily_quote(c, day) for c in (new, old, "800001.BJ")])
    daily = store.publish("daily", day, source)
    incomplete = False

    async def query(endpoint, params, fields, *, guard=None):
        assert endpoint == "stk_mins"
        assert params["ts_code"] == old
        points = sorted(grid(day, params["freq"]))
        if incomplete:
            points[1] = points[0]
        return pd.DataFrame(
            {
                "ts_code": old,
                "trade_time": points,
                "open": 10,
                "high": 12,
                "low": 9,
                "close": 11,
                "vol": 1,
                "amount": 10,
            }
        )

    monkeypatch.setattr(client, "query", query)
    request = {"datasets": ["stk_mins", "stk_mins_1min"], "day": day}
    result = await app.call("tushare_download", **request)
    assert result.success, result
    assert len(result.answer) == 3
    for freq, count in [("1min", 241), ("5min", 49), ("15min", 17)]:
        name = "stk_mins_" + freq
        info = store.info(name, day)
        assert (info["raw_expected"], info["expected"], info["aliases"]) == (2, 1, {new: old})
        rows = store.snapshot([name], day, day).table(name, day)
        assert rows["ts_code"].to_list() == [old] * count
    assert store.info("daily", day)["revision"] == daily["revision"]
    assert store.snapshot(["daily"], day, day).table("daily", day).height == 3

    before = store.info("stk_mins_1min", day)
    incomplete = True
    assert not (await app.call("tushare_download", datasets=["stk_mins_1min"], day=day)).success
    assert store.info("stk_mins_1min", day) == before


def test_historical_minutes_use_pinned_daily_revision_and_keep_unconfirmed_funds(tmp_path):
    store = Market(tmp_path)
    day = "20161014"
    codes = ["601360.SH", "001872.SZ", "000022.SZ"]
    source = pd.DataFrame([_daily_quote(c, day) for c in codes])
    store.publish("daily", day, source)
    targets, first, _ = minutes.minute_requirements(store, "a_stock", day, "1min", {})
    assert targets == ["000022.SZ", "601313.SH"]
    source.loc[1, "vol"] += 1
    store.publish("daily", day, source)
    targets, second, _ = minutes.minute_requirements(store, "a_stock", day, "1min", {})
    assert targets == ["000022.SZ", "001872.SZ", "601313.SH"]
    assert second != first
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["160641.SZ"], "list_date": ["20250708"]}))
    store.publish("fund_daily", day, pd.DataFrame({"ts_code": ["160641.SZ"]}))
    assert minutes.minute_requirements(store, "a_etf", day, "1min", {})[0] == ["160641.SZ"]


@pytest.mark.parametrize(
    ("new", "old", "day", "end", "kind"),
    [
        ("160513.SZ", "150043.SZ", "20140609", "20140610", "historical_share_classes"),
        ("161505.SZ", "150079.SZ", "20140424", "20140425", "historical_share_classes"),
        ("160812.SZ", "184690.SZ", "20140403", "20140404", "aliases"),
        ("160813.SZ", "184699.SZ", "20141104", "20141105", "aliases"),
        ("160918.SZ", "184691.SZ", "20140409", "20140410", "aliases"),
        ("160919.SZ", "184701.SZ", "20141225", "20141226", "aliases"),
        ("160641.SZ", "184801.SZ", "20240814", "20250708", "aliases"),
        ("159925.SZ", "184688.SZ", "20130208", "20130218", "aliases"),
        ("160133.SZ", "184698.SZ", "20140702", "20140703", "aliases"),
        ("165313.SZ", "150003.SZ", "20130315", "20130318", "aliases"),
        ("160916.SZ", "150002.SZ", "20120724", "20120727", "aliases"),
        ("160512.SZ", "184705.SZ", "20110421", "20110422", "aliases"),
        ("160211.SZ", "184703.SZ", "20091016", "20091019", "aliases"),
        ("161810.SZ", "184706.SZ", "20090630", "20090701", "aliases"),
    ],
)
def test_historical_fund_listing_and_share_classes(new, old, day, end, kind):
    import polars as pl

    both = pl.DataFrame([_daily_quote(c, day) for c in (new, old)])
    details = {}
    assert historical_codes(both, day, {new}, fund=True, details=details) == {old}
    assert details[kind] == {new: old}
    assert details["expected_volume"] == {old: 12300}
    assert details["raw_missing"] == [new]
    if kind == "historical_share_classes":
        assert "aliases" not in details
    assert historical_codes(both.head(1), day, {new}, fund=True) == {new}
    assert historical_codes(both.tail(1), day, set(), fund=True) == {old}
    conflict = both.with_columns(pl.Series("vol", [123, 124]))
    assert historical_codes(conflict, day, {new}, fund=True) == {new, old}
    expired = both.with_columns(pl.lit(end).alias("trade_date"))
    assert historical_codes(expired, end, {new}, fund=True) == {new}


@pytest.mark.parametrize(
    ("source", "symbol", "day"),
    [
        ("1618111.SZ", "161811.SZ", "20091030"),
        ("1642051.SZ", "164205.SZ", "20150506"),
        ("1601231.SZ", "160123.SZ", "20160816"),
        ("5010021.SH", "501002.SH", "20181224"),
        ("5020001.SH", "502000.SH", "20181224"),
        ("5020201.SH", "502020.SH", "20181224"),
        ("5020561.SH", "502056.SH", "20181224"),
        ("161022A.SZ", "161022.SZ", "20210816"),
        ("1610221.SZ", "161022.SZ", "20240130"),
    ],
)
def test_fund_daily_variant_requires_listed_minute_symbol(tmp_path, source, symbol, day):
    store = Market(tmp_path)
    quote = _daily_quote(source, day)
    store.publish("fund_daily", day, pd.DataFrame([quote]))
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["510300.SH"]}))
    assert minutes.minute_requirements(store, "a_etf", day, "1min", {})[0] == []
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [symbol]}))
    details = {}
    assert minutes.minute_requirements(store, "a_etf", day, "1min", details)[0] == [symbol]
    assert details["aliases"] == {source: symbol}
    assert details["expected_volume"] == {symbol: 12300}
    assert details["raw_expected"] == 0
    assert details["expected"] == 1
    assert store.snapshot(["fund_daily"], day, day).table("fund_daily", day)["ts_code"].to_list() == [source]


def test_fund_variants_keep_native_quotes_and_reject_ambiguous_inputs():
    import polars as pl

    source, symbol, day = "161022A.SZ", "161022.SZ", "20210816"
    quote = _daily_quote(source, day)
    for date in ("20210815", "20210817"):
        frame = pl.DataFrame([_daily_quote(source, date)])
        assert not historical_codes(frame, date, set(), fund=True, fund_symbols={symbol})
    unknown = pl.DataFrame([_daily_quote("161022B.SZ", day)])
    assert not historical_codes(unknown, day, set(), fund=True, fund_symbols={symbol})
    assert not historical_codes(pl.DataFrame([quote]), day, set(), fund=False)
    both = pl.DataFrame([quote, dict(_daily_quote(symbol, day), vol=456)])
    details = {}
    assert historical_codes(both, day, {symbol}, fund=True, fund_symbols={symbol}, details=details) == {
        symbol
    }
    assert not details
    for rows in (
        [quote, quote],
        [dict(quote, vol=-1)],
        [dict(quote, trade_date="20210817")],
        [{"ts_code": source}],
    ):
        with pytest.raises(ValueError, match="fund_daily"):
            historical_codes(pl.DataFrame(rows), day, set(), fund=True, fund_symbols={symbol})


@pytest.mark.parametrize(
    ("new", "old", "day", "market"),
    [
        ("601360.SH", "601313.SH", "20161014", "stk"),
        ("001872.SZ", "000022.SZ", "20131114", "stk"),
        ("160919.SZ", "184701.SZ", "20140916", "etf"),
        ("160513.SZ", "150043.SZ", "20130402", "etf"),
        ("1601231.SZ", "160123.SZ", "20150305", "etf"),
    ],
)
async def test_minute_download_keeps_historical_code_and_checks_volume(
    app, client, monkeypatch, tmp_path, new, old, day, market
):
    store = client.store
    rows = [_daily_quote(new, day)]
    source = "daily"
    if market == "etf":
        source = "fund_daily"
        if new == "1601231.SZ":
            store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [old]}))
        else:
            store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [new]}))
            rows.append(_daily_quote(old, day))
    store.publish(source, day, pd.DataFrame(rows))
    extra = 0

    async def query(endpoint, params, fields, *, guard=None):
        assert endpoint == market + "_mins"
        assert params["ts_code"] == old
        points = sorted(grid(day, params["freq"]))
        bars = pd.DataFrame(
            {
                "ts_code": old,
                "trade_time": points,
                "open": 10,
                "high": 12,
                "low": 9,
                "close": 11,
                "vol": 0,
                "amount": 0,
            }
        )
        bars.loc[1, "vol"] = 12300 + extra
        return bars

    monkeypatch.setattr(client, "query", query)
    datasets = [market + "_mins", market + "_mins_1min"]
    result = await app.call("tushare_download", datasets=datasets, day=day)
    assert result.success, result
    assert len(result.answer) == 3
    for item in result.answer:
        name = item["dataset"]
        assert item["expected_volume"] == {old: 12300}
        assert item["raw_missing"] == ([] if new == "1601231.SZ" else [new])
        assert set(store.snapshot([name], day, day).table(name, day)["ts_code"]) == {old}
    name = datasets[1]
    before = store.info(name, day)
    extra = 1
    retry = await app.call("tushare_download", datasets=[name], day=day)
    assert not retry.success
    assert "volume mismatch" in retry.metadata["failures"][0]["error"]
    assert store.info(name, day) == before
    cached = tmp_path / "batch.parquet"
    bad = await query(datasets[0], {"ts_code": old, "freq": "1min"}, ())
    bad.assign(freq="1min").to_parquet(cached)
    assert batches.read_batch(cached, day, "1min", [old], before["expected_volume"]) is None


@pytest.mark.parametrize("etf", [False, True])
async def test_minute_retry_reuses_only_complete_batches(
    app, client, tmp_path, monkeypatch, etf, check_workers
):
    store = Market(tmp_path / "resource/tushare")
    codes = [f"{600000 + i}.SH" for i in range(25)]
    if etf:
        codes = [f"{510000 + i}.SH" for i in range(25)]
        store.publish("etf_basic", "static", pd.DataFrame({"ts_code": codes}))
        store.publish("fund_daily", DAY, pd.DataFrame({"ts_code": [*codes, "501001.SH"]}))
    else:
        store.publish("daily", DAY, pd.DataFrame({"ts_code": [*codes, "800001.BJ"]}))
    points = sorted(grid(DAY, "1min"))
    calls = []
    check_workers(
        (Market, "snapshot"),
        (pd, "read_parquet"),
        (pd, "concat"),
        (batches, "minute_gaps"),
        (publication, "validate"),
        (pd.DataFrame, "to_parquet"),
        (Market, "publish"),
        (Market, "observe"),
    )
    loop_thread = threading.get_ident()

    async def query(endpoint, params, fields, *, guard=None):
        assert threading.get_ident() == loop_thread
        symbols = params["ts_code"].split(",")
        calls.append(symbols)
        if len(calls) == 2:
            raise ValueError("Interrupted")
        return pd.DataFrame(
            [
                {
                    "ts_code": c,
                    "trade_time": t,
                    "open": 1.0,
                    "high": 1.0,
                    "low": 1.0,
                    "close": 1.0,
                    "vol": 1.0,
                    "amount": 1.0,
                }
                for c in symbols
                for t in points
            ]
        )

    monkeypatch.setattr(client, "query", query)
    dataset = "etf_mins_1min" if etf else "stk_mins_1min"
    # A different cron timestamp must reuse the completed first batch.
    now = datetime(2024, 1, 3, 20, 30, tzinfo=SHANGHAI)
    monkeypatch.setattr(schedule, "plan", lambda store, datasets, now, **kwargs: iter([(dataset, DAY, {})]))
    manager = app.job_manager
    job = manager.jobs["tushare_minutes_cron"]
    assert not (await tick(manager, job.name, due=now.isoformat())).success
    assert store.info(dataset, DAY) is None
    stale = store.state(dataset, DAY) / "partial" / "older.parquet"
    stale.touch()
    now += timedelta(days=1)
    result = await tick(manager, job.name, due=now.isoformat())
    assert not stale.exists()
    assert result.success, result
    assert list(map(len, calls)) == [24, 1, 1]
    assert result.answer[0]["rows"] == 25 * 241


async def test_tushare_schedules_without_credentials(app, client, tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    provider = AsyncMock()
    monkeypatch.setattr(client, "query", provider)
    manager = app.job_manager
    jobs = [j for name, j in manager.jobs.items() if name.startswith("tushare_") and name.endswith("_cron")]
    assert len(jobs) == 13
    for job in jobs:
        result = await tick(manager, job.name, "scheduled")
        assert result.success
        assert result.answer == []
        assert result.metadata["skipped"] == "missing_tushare_token"
    provider.assert_not_awaited()
    assert not (tmp_path / "resource/tushare").exists()


def test_tushare_plugin_with_operations():
    settings = FinanceMcpApp.plan(
        {"schedules": {"finance-tushare.tushare_live_cron": {"enabled": False}}},
        managed=True,
    ).config
    assert {"tushare_download", "manage_service", "news_read"} <= settings.jobs.keys()
    assert not settings.jobs["tushare_download"].expose
    assert settings.jobs["tushare_daily_cron"].enabled
    assert settings.jobs["tushare_daily_cron"].steps
    assert not settings.schedules["tushare_live_cron"].enabled


async def test_custom_resource_dir(tmp_path, monkeypatch):
    provider = AsyncMock(
        return_value=pd.DataFrame({"ts_code": [CODE], "trade_date": [DAY], "adj_factor": [1.1]})
    )
    async with FinanceMcpApp(workspace={"root": str(tmp_path), "resource_dir": "data/feeds"}) as service:
        client = await service.graph.get("tushare", "default")
        monkeypatch.setattr(client, "query", provider)
        result = await service.call("tushare_download", datasets=["adj_factor"], day=DAY)
        assert result.success, result
        assert (tmp_path / "data/feeds/tushare/a_stock/2024" / DAY / "adj_factor.parquet").is_file()
        assert not (tmp_path / "resource").exists()
        assert not (tmp_path / "tushare").exists()


async def test_all_catalog_routes(app, client, monkeypatch):
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    assert len(CATALOG) == 286
    for name, meta in CATALOG.items():
        spec = API_REGISTRY.get(name)
        assert meta["params"]
        assert not meta.get("date") or meta["date"] in meta["params"]
        assert "token" not in meta["params"]
        if spec:
            assert (spec.mode == "realtime") == meta["live"]
            continue
        job = "tushare_realtime" if meta["live"] else "tushare_download"
        response = await app.call(job, datasets=[name])
        assert response.success, (name, response)
        assert provider.call_args.args[0] == name


@pytest.mark.parametrize("payload", [{"code": 0, "data": None}, None, [], {}])
async def test_malformed_page(app, monkeypatch, payload):
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=payload))
    result = await app.call("tushare_download", datasets=["daily"], day=DAY)
    assert not result.success
    assert "Malformed" in result.metadata["failures"][0]["error"]


@pytest.mark.parametrize(("api", "code"), [("rt_k", CODE), ("rt_etf_k", "510300.SH")])
async def test_snapshot_is_available_on_demand(app, client, monkeypatch, api, code):
    provider = AsyncMock(return_value=pd.DataFrame([{"ts_code": code, "open": 10}]))
    monkeypatch.setattr(client, "fetch", provider)
    result = await app.call("tushare_realtime", datasets=[api], params={"ts_code": code})
    assert result.success
    provider.assert_awaited_once_with(api, {"ts_code": code})
    assert client.store.file(api, result.answer[0]["day"]).parent.name == api


@pytest.mark.parametrize("freq", ["1min", "5min", "15min"])
async def test_minute_coverage_rechecks_old_fund_roster_and_grid(app, client, freq):
    day, old, current = "20250707", "184801.SZ", "510300.SH"
    store = client.store
    dataset = "etf_mins_" + freq
    args = {"dataset": dataset, "partition": day}

    async def coverage():
        result = await app.call("tushare_coverage", **args)
        assert result.success, result
        return result.answer

    def bars(code):
        frame = pd.DataFrame({"trade_time": sorted(grid(day, freq)), "freq": freq, **_daily_quote(code, day)})
        frame["vol"] = 0
        frame.loc[1, "vol"] = 12300
        return frame

    current_rows = bars(current)
    original = store.publish(dataset, day, current_rows, expected=1, missing=[])
    assert not (await coverage())["complete"]
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [current]}))
    store.publish("fund_daily", day, pd.DataFrame([_daily_quote(current, day)]))
    assert (await coverage())["complete"]
    store.publish("fund_daily", day, pd.DataFrame([_daily_quote(c, day) for c in (current, old)]))
    result = await coverage()
    assert not result["complete"]
    assert result["partition"]["missing"] == [old]
    assert result["partition"]["expected"] == 2
    assert store.info(dataset, day)["revision"] == original["revision"]
    assert store.info(dataset, day)["missing"] == []

    for issue in ["duplicate", "volume", "unexpected", "complete"]:
        history = bars(old)
        if issue == "duplicate":
            history.loc[1, "trade_time"] = history.loc[0, "trade_time"]
        if issue == "volume":
            history.loc[1, "vol"] += 1
        if issue == "unexpected":
            history = pd.concat([history, bars("160641.SZ")])
        store.publish(dataset, day, pd.concat([current_rows, history]))
        result = await coverage()
        assert result["complete"] == (issue == "complete")
        if issue == "unexpected":
            assert result["partition"]["unexpected"] == ["160641.SZ"]


async def test_custom_minutes_leave_full_day_untouched(app, client, tmp_path, monkeypatch):
    row = {"ts_code": CODE, "trade_time": "2024-01-03 09:35:00", "close": 10.0}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    result = await app.call(
        "tushare_download", datasets=["stk_mins"], day=DAY, params={"ts_code": CODE, "freq": "5min"}
    )
    assert result.success, result
    assert result.answer[0]["day"].startswith(DAY + "-")
    assert Market(tmp_path / "resource/tushare").info("stk_mins", DAY) is None
    assert provider.call_args.args[1]["freq"] == "5min"
    coverage = await app.call("tushare_coverage", dataset="stk_mins", partition=result.answer[0]["day"])
    assert coverage.answer["complete"]


async def test_default_quota_and_snapshot_spacing(client, monkeypatch):
    monkeypatch.setattr(tushare, "time", SimpleNamespace(time=lambda: 100.0))
    assert client._claim("account", "rt_k", 0.2) == 0
    assert client._claim("account", "daily", 0.2) == pytest.approx(0.2)
    assert client._claim("account", "rt_k", 0.2) == 3
    assert client._claim("other", "rt_etf_k", 0.2) == 0
    assert client._claim("other", "rt_etf_k", 0.2) == 1.5


@pytest.mark.parametrize(
    ("clock", "name", "opened", "pause"),
    [
        ("09:19", "us_daily", 1, False),
        ("09:20", "us_daily", 1, True),
        ("09:25", "stk_limit", 1, False),
        ("09:25", "suspend_d", 1, False),
        ("10:00", "suspend_d", 1, True),
        ("09:26", "stk_auction", 1, False),
        ("09:30", "stk_auction", 1, True),
        ("12:00", "index_global", 1, True),
        ("12:00", "index_global", 0, False),
        ("15:05", "us_daily", 1, True),
        ("15:10", "us_daily", 1, False),
    ],
)
async def test_scheduled_download_protection(client, monkeypatch, clock, name, opened, pause):
    now = datetime.fromisoformat(f"2024-01-03T{clock}").replace(tzinfo=SHANGHAI)
    monkeypatch.setattr(schedule, "datetime", SimpleNamespace(now=lambda tz: now))
    client.store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [opened]}))
    sleep = AsyncMock()
    monkeypatch.setattr(schedule, "asyncio", SimpleNamespace(sleep=sleep, to_thread=asyncio.to_thread))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    await schedule.guard(client.store, name, {"trade_date": DAY})
    waits = [c.args[0] for c in sleep.await_args_list if c.args[0] > 0]
    assert waits == ([(now.replace(hour=15, minute=10) - now).total_seconds()] if pause else [])


@pytest.mark.parametrize(
    ("market", "codes"),
    [
        ("hk", ["00013.HK", "00013!.HK", "03668!AE.HK"]),
        ("us", ["DNGCF!!!!!!!!!!", "PVILF!AA"]),
    ],
)
async def test_financial_codes_preserved_on_refresh(app, client, monkeypatch, market, codes):
    name = f"{market}_fina_indicator"
    store = client.store
    store.publish(f"{market}_basic", "static", pd.DataFrame({"ts_code": codes}))

    async def fetch(dataset, query, **kwargs):
        assert dataset == name
        row = dict.fromkeys(API_REGISTRY[name].sort_fields, DAY)
        row["ts_code"] = query["ts_code"]
        return pd.DataFrame([row])

    monkeypatch.setattr(client, "fetch", fetch)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert {item["day"] for item in result.answer} == set(codes)
    for code in codes:
        assert (store.root / market / name / f"{code}.parquet").is_file()
        args = {"dataset": name, "partition": code}
        assert (await app.call("tushare_coverage", **args)).answer["complete"]
        read = await app.call("tushare_read", **args, columns=["ts_code"])
        assert read.answer["rows"] == [{"ts_code": code}]


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("daily", "A!B"),
        ("hk_fina_indicator!", "00013.HK"),
        ("hk_fina_indicator", "../00013!.HK"),
        ("us_fina_indicator", "A!B/C"),
        ("us_fina_indicator", "!AA"),
        ("us_fina_indicator", "A" + "!" * 128),
    ],
)
def test_financial_partition_boundaries(tmp_path, name, code):
    store = Market(tmp_path)
    for path in (store.file, store.state):
        with pytest.raises(ValueError, match="Invalid market key"):
            path(name, code)


async def test_earlier_financial_cutoff_preserves_current_history(app, client, monkeypatch):
    name = "us_fina_indicator"
    provider = AsyncMock(
        return_value=pd.DataFrame(
            [
                {
                    "ts_code": "AAPL",
                    "end_date": "20231231",
                    "report_type": "1",
                    "date_type": "Q4",
                    "notice_date": DAY,
                }
            ]
        )
    )
    monkeypatch.setattr(client, "fetch", provider)
    args = {"datasets": [name], "params": {"ts_code": "AAPL"}}
    result = await app.call("tushare_download", day=DAY, **args)
    assert result.success, result
    assert not (await app.call("tushare_download", day="20230101", **args)).success
    assert client.store.info(name, "AAPL")["cutoff"] == DAY
    assert provider.await_count == 1


async def test_us_financial_schedule(app, client, monkeypatch):
    from unittest.mock import ANY

    job = "tushare_us_financial_cron"
    now = datetime(2026, 12, 19, 15, 15, tzinfo=SHANGHAI)
    monkeypatch.setattr(collection, "clock", lambda ctx: now)
    client.store.publish("us_basic", "static", pd.DataFrame({"ts_code": ["AAPL", "AAPL"]}))
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    manager = app.job_manager
    result = await tick(manager, job, "scheduled")
    assert result.success, result
    provider.assert_awaited_once_with(
        "us_fina_indicator",
        {"ts_code": "AAPL", "start_date": "20100101", "end_date": "20261218"},
        (),
        paginated=True,
        guard=ANY,
    )


async def test_suspension_events_preserve_distinct_records_and_last_good_version(app, client, monkeypatch):
    name = "suspend_d"
    spec = API_REGISTRY[name]
    assert spec.market == "a_stock"
    assert spec.paginated
    assert len(API_REGISTRY) == 55
    timing = "10:40-10:50,11:28-13:08"
    first = page(spec.request_fields, [CODE, DAY, "S", timing], more=True)
    second = page(spec.request_fields, [CODE, DAY, "R", None])
    empty = {"code": 0, "data": {"fields": list(spec.request_fields), "items": []}}
    provider = AsyncMock(side_effect=[first, second, empty])
    monkeypatch.setattr(tushare, "request", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"trade_date": DAY, "offset": 0, "limit": 1000},
        {"trade_date": DAY, "offset": 1, "limit": 1000},
    ]
    saved = client.store.info(name, DAY)
    table = client.store.snapshot([name], DAY, DAY).table(name, DAY)
    assert set(table.rows()) == {(CODE, DAY, "S", timing), (CODE, DAY, "R", None)}
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.answer[0]["status"] == "empty"
    assert client.store.info(name, DAY) == saved


def test_market_retention_and_claim(tmp_path):
    store = Market(tmp_path)
    day = "20241108"
    for i in range(9):
        frame = pd.DataFrame({"ts_code": [CODE], "close": [i]})
        store.publish("daily", day, frame)
        store.publish("hk_fina_indicator", "00700.HK", frame)
    folder = tmp_path / "a_stock" / "2024" / day
    assert (folder / "daily.parquet").is_file()
    assert len(list(folder.glob("*.parquet"))) == 7
    assert len(list((tmp_path / "hk" / "hk_fina_indicator").glob("*.parquet"))) == 1
    with store.claim("daily", day), pytest.raises(ValueError, match="already"), store.claim("daily", day):
        pass
    with pytest.raises(ValueError, match=r"Unsafe|Invalid"):
        store.file("daily", "../home")
    with pytest.raises(ValueError, match="Superseded"):
        store.publish("daily", day, pd.DataFrame({"ts_code": [CODE]}), started="2000")


def test_schedule_uses_local_sessions_and_month_end(tmp_path):
    store = Market(tmp_path)
    dates = pd.date_range("2024-01-01", "2024-02-29")
    frame = pd.DataFrame(
        {"cal_date": dates.strftime("%Y%m%d"), "is_open": [int(d.weekday() < 5) for d in dates]}
    )
    for name in ("trade_cal", "hk_tradecal", "us_tradecal"):
        store.publish(name, "static", frame)
    now = datetime(2024, 2, 5, 9, 10, tzinfo=SHANGHAI)
    days = schedule.calendar(store)
    assert schedule.month_end(days, now) == "20240131"
    assert schedule.month_end(days, now.replace(day=29)) == "20240229"
    assert schedule.scheduled_days(store, "close", now, 2) == ["20240205", "20240202"]
    assert schedule.scheduled_days(store, "hk_close", now, 2) == ["20240205", "20240202"]
    assert schedule.scheduled_days(store, "open", now.replace(day=4), 1) == []
    assert schedule.scheduled_days(store, "reference", now, 1) == ["20240205"]
    assert not schedule.scheduled_days(store, "reference", now.replace(minute=26), 1)
    assert schedule.scheduled_days(store, "hk_open", now.replace(minute=15), 1)
    assert not schedule.scheduled_days(store, "global", now.replace(hour=10, minute=0), 1)
    assert schedule.scheduled_days(store, "global", now.replace(day=4, hour=10, minute=0), 1)
    assert schedule.scheduled_days(store, "us_close", now.replace(day=6, hour=15), 2) == [
        "20240205",
        "20240202",
    ]
    assert not schedule.scheduled_days(store, "us_close", now.replace(day=6, hour=10, minute=0), 2)
    assert schedule.scheduled_days(store, "us_close", now.replace(day=3, hour=11, minute=0), 1) == [
        "20240202"
    ]
    assert not schedule.scheduled_days(store, "us_close", now.replace(hour=6, minute=0), 1)
    assert schedule.scheduled_days(store, "hk_financial", now.replace(hour=22, minute=0), 1)
    assert not schedule.scheduled_days(store, "hk_financial", now, 1)
    with pytest.raises(KeyError):
        schedule.trading_days(days, now, 100)


@pytest.mark.parametrize(("month", "expected"), [(6, [18, 19, 20, 21]), (12, [19, 20, 21, 22])])
def test_us_clock_and_early_close(month, expected):
    times = [datetime(2024, month, 3, h, 25, tzinfo=SHANGHAI) for h in range(18, 23)]
    assert [t.hour for t in times if schedule.scheduled_days(None, "us_open", t, 1)] == expected
    start, end = schedule.us_hours(datetime(2024, 11, 29, tzinfo=SHANGHAI))
    assert (start.day, start.hour, end.hour) == (30, 2, 11)


async def test_cold_start_repairs_missing_including_halted(app, client, monkeypatch):
    store = client.store
    halted = "600001.SH"
    store.publish(
        "suspend_d", DAY, pd.DataFrame({"ts_code": [halted], "suspend_type": ["S"], "suspend_timing": [None]})
    )
    session = LiveSession(client, client.store, "a_stock", DAY)
    now = datetime(2024, 1, 3, 9, 33, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr(
        "finance_mcp.components.tushare.collection.realtime.datetime", SimpleNamespace(now=lambda tz: now)
    )

    def history(code):
        return pd.DataFrame(
            [
                {
                    "code": code,
                    "open": 10,
                    "low": 10,
                    "high": 10,
                    "time": f"2024-01-03 09:{m}:00",
                    "close": 10,
                    "vol": 2 if code == CODE and m >= 32 else 0,
                    "amount": 0,
                }
                for m in (30, 31, 32, 33)
            ]
        )

    from finance_mcp.components.tushare.collection.realtime import valid

    codes = [CODE, halted]
    atomic(store.state("rt_min", DAY) / "universe.json", codes)
    raw = valid(history(CODE), now, codes)
    store.publish("rt_min_0931", DAY, raw[raw.slot == "0931"], missing=[halted])
    args = {"dataset": "rt_min_0931", "partition": DAY}
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    provider = AsyncMock(side_effect=lambda api, params, fields: history(params["ts_code"]))
    monkeypatch.setattr(client, "query", provider)
    result = await session.repair("rt", "0933", codes, now.replace(second=55))
    assert result[0]["rows"] == 5
    assert not await session.repair("rt", "0933", codes, now.replace(second=55))
    assert provider.await_count == 2
    assert {call.args[1]["ts_code"] for call in provider.await_args_list} == set(codes)
    assert all(call.args[0] == "rt_min_daily" for call in provider.await_args_list)
    assert len((await app.call("tushare_read", **args)).answer["rows"]) == 1
    assert (await app.call("tushare_coverage", **args, view="combined")).answer["complete"]
    combined = await app.call("tushare_read", **args, view="combined", columns=["ts_code"], offset=1)
    assert combined.answer["rows"] == [{"ts_code": halted}]
    assert (await app.call("tushare_read", **args, view="traded")).answer["rows"] == []
    args["dataset"] = "rt_min_0932"
    traded = await app.call("tushare_read", **args, view="traded")
    assert traded.answer["rows"] == [{"ts_code": CODE, "first_slot": "0932"}]
    assert traded.answer["partition"]["received"] == 6
    assert (await app.call("tushare_coverage", **args, view="combined")).answer["complete"]
    assert not (await app.call("tushare_read", dataset="daily", partition=DAY, view="combined")).success


async def test_partial_etf_minute_keeps_zero_volume_and_rejects_duplicates(app, client, monkeypatch):
    session = LiveSession(client, client.store, "a_etf", DAY)
    codes = ["589610.SH", "589910.SH", "510300.SH"]
    atomic(client.store.state("rt_etf_min", DAY) / "universe.json", codes)
    now = datetime(2024, 1, 3, 9, 30, 54, tzinfo=SHANGHAI)
    clock = SimpleNamespace(now=lambda tz: now)
    monkeypatch.setattr("finance_mcp.components.tushare.collection.realtime.datetime", clock)
    row = {
        "ts_code": codes[0],
        "trade_time": "2024-01-03 09:30:00",
        "close": 1,
        "vol": 0,
        "amount": 0,
        "freq": "1MIN",
    }
    row.update(open=1, high=1, low=1)
    duplicate = {**row, "ts_code": codes[1]}

    async def quote(api, params, fields):
        nonlocal now
        now = now.replace(second=57)
        return pd.DataFrame([row, duplicate, duplicate, {**row, "ts_code": codes[2], "freq": "5MIN"}])

    monkeypatch.setattr(client, "query", quote)
    [info] = await session.poll("rt_etf_min", "0930", codes, now.replace(second=57))
    assert info["missing"] == sorted(codes[1:])
    assert info["rows"] == 1
    args = {"dataset": "rt_etf_min_0930", "partition": DAY}
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    # An overlapping repair cannot overwrite an original zero-volume observation.
    repairs = pd.DataFrame([{**row, "ts_code": c, "vol": 1, "slot": "0930"} for c in codes])
    client.store.publish("rt_etf_min_daily_0932", DAY, repairs)
    combined = (await app.call("tushare_read", **args, view="combined")).answer
    assert [r["vol"] for r in combined["rows"]] == [1, 0, 1]
    assert combined["partition"]["coverage"] == 1
    traded = (await app.call("tushare_read", **args, view="traded")).answer
    assert {r["ts_code"] for r in traded["rows"]} == set(codes[1:])


async def test_repeated_repair_keeps_previous_symbols(client, monkeypatch):
    session = LiveSession(client, client.store, "a_stock", DAY)
    now = datetime(2024, 1, 3, 9, 31, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr(
        "finance_mcp.components.tushare.collection.realtime.datetime", SimpleNamespace(now=lambda tz: now)
    )
    codes = [CODE, "600001.SH"]
    for code in codes:
        data = pd.DataFrame(
            [{"code": code, "time": "2024-01-03 09:30:00", "close": 10, "vol": 2, "amount": 20}]
        )
        data = data.assign(open=10, high=10, low=10)
        monkeypatch.setattr(client, "query", AsyncMock(return_value=data))
        await session.repair("rt", "0931", codes, now.replace(second=55))
    name = "rt_min_daily_0931"
    assert client.store.snapshot([name]).table(name, DAY)["ts_code"].to_list() == codes


async def test_realtime_complete_day_has_no_repairs(client, monkeypatch):
    from finance_mcp.components.tushare.quality.minutes import SLOTS

    session = LiveSession(client, client.store, "a_stock", DAY)
    provider = AsyncMock()
    monkeypatch.setattr(client, "query", provider)
    gaps = client.store.state("rt_min_daily", DAY) / "gaps.json"
    atomic(gaps, {slot: [] for slot in SLOTS})
    now = datetime.now(SHANGHAI)
    [report] = await session.repair("rt", "1505", [CODE], now + timedelta(minutes=1))
    assert report["status"] == "complete"
    assert report["remaining"] == 0
    provider.assert_not_called()


async def test_real_http_retry_gate(client, monkeypatch, check_workers):
    import httpx

    check_workers(
        (httpx.AsyncClient, "__init__"),
        (httpx.Response, "json"),
        (tushare, "_dataframe"),
        (Market, "observe"),
    )
    responses = iter([httpx.Response(429), httpx.Response(200, json=page(["ts_code"], [CODE]))])

    async def send(*args, **kwargs):
        return next(responses)

    monkeypatch.setattr(httpx.AsyncClient, "request", send)
    gate = AsyncMock()
    await client.query("daily", {}, guard=gate)
    assert gate.await_count == 2


async def test_incomplete_index_refresh_cannot_replace_full_file(app, client, monkeypatch):
    codes = ["SPX", "IXIC"]
    monkeypatch.setitem(client.index_codes, "global", tuple(codes))
    complete = [pd.DataFrame({"ts_code": [code], "trade_date": [DAY]}) for code in codes]
    monkeypatch.setattr(client, "query", AsyncMock(side_effect=[*complete, complete[0], pd.DataFrame()]))
    assert (await app.call("tushare_download", datasets=["index_global"])).success
    old = client.store.info("index_global")
    partial = await app.call("tushare_download", datasets=["index_global"])
    assert not partial.success
    assert partial.metadata["failures"][0]["empty_codes"] == ["IXIC"]
    assert old == client.store.info("index_global")


async def test_margin_schedule_uses_previous_open_day(app, client, monkeypatch):
    from croniter import croniter

    monday = datetime(2026, 12, 21, 8, 0, tzinfo=SHANGHAI)
    dates = pd.date_range("2026-12-17", "2026-12-22")
    calendar = pd.DataFrame({"cal_date": dates.strftime("%Y%m%d"), "is_open": [1, 1, 0, 0, 1, 0]})
    client.store.publish("trade_cal", "static", calendar)
    manager = app.job_manager
    job = manager.jobs["tushare_open_cron"]

    async def query(endpoint, params, *args, **kwargs):
        if endpoint in {"adj_factor", "stk_limit"}:
            return pd.DataFrame({"ts_code": [CODE], "trade_date": [params["trade_date"]], "adj_factor": 1.0})
        return pd.DataFrame()

    provider = AsyncMock(side_effect=query)
    monkeypatch.setattr(client, "query", provider)
    for offset in range(121):
        now = monday + timedelta(minutes=offset)
        if not croniter.match(app.config.schedules[job.name].cron, now):
            continue
        provider.reset_mock()
        result = await tick(manager, job.name, "scheduled", now.isoformat())
        assert result.success, result.metadata
        requests = {call.args[0]: call.args[1]["trade_date"] for call in provider.await_args_list}
        expected = {}
        if now.hour == 9 and now.minute <= 25:
            expected = dict.fromkeys(schedule.PREOPEN, "20261221")
        if offset == 75:
            expected["etf_share_size"] = "20261218"
        if offset in (35, 65):
            expected["margin_detail"] = "20261218"
        assert requests == expected
        assert {item["dataset"]: item["day"] for item in result.answer} == expected
    assert all(
        croniter.match(app.config.schedules[job.name].cron, monday + timedelta(minutes=m)) for m in (35, 65)
    )
    # A missing premarket table must not suppress the previous session's refresh.
    provider.reset_mock()
    provider.side_effect = None
    provider.return_value = pd.DataFrame()
    failed = await tick(manager, job.name, "scheduled", monday.replace(hour=9, minute=5).isoformat())
    assert not failed.success
    assert any(call.args[0] == "margin_detail" for call in provider.await_args_list)
    holiday = monday.replace(day=22, minute=35)
    assert not schedule.scheduled_days(client.store, "margin", holiday, 1)


async def test_late_margin_reports_exchange_counts_without_overwriting(app, client, monkeypatch):
    name = "margin_detail"
    complete = pd.DataFrame({"trade_date": [DAY] * 3, "ts_code": [CODE, "000001.SZ", "800001.BJ"]})
    monkeypatch.setattr(client, "query", AsyncMock(side_effect=[complete, complete.head(1)]))
    assert (await app.call("tushare_download", datasets=[name], day=DAY)).success
    info = client.store.info(name, DAY)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success
    assert result.answer[0]["status"] == "pending"
    assert result.answer[0]["exchange_rows"] == {"SH": 1, "SZ": 0, "BJ": 0}
    assert client.store.info(name, DAY) == info


def test_publication_rolls_back_metadata_failure(tmp_path, monkeypatch):
    from finance_mcp.components.tushare import store

    original = store.atomic
    market = Market(tmp_path)
    name = "us_fina_indicator"
    market.publish(name, "AAPL", pd.DataFrame({"close": [1]}))
    previous = market.info(name, "AAPL")

    def fail(path, data):
        if path.name == "info.json":
            raise OSError("full")
        original(path, data)

    monkeypatch.setattr(store, "atomic", fail)
    with pytest.raises(OSError, match="full"):
        market.publish(name, "AAPL", pd.DataFrame({"close": [2]}))
    assert market.info(name, "AAPL") == previous
    assert pd.read_parquet(market.file(name, "AAPL")).to_dict("records") == [{"close": 1}]


@pytest.mark.parametrize(
    ("job", "api", "code", "roster"),
    [
        ("tushare_live_cron", "rt_min", CODE, "stock_basic"),
        ("tushare_etf_cron", "rt_etf_min", "589610.SH", "etf_basic"),
    ],
)
async def test_scheduled_live_open_only_collects_minutes(app, client, monkeypatch, job, api, code, roster):
    now = datetime(2024, 1, 3, 9, 30, 6, tzinfo=SHANGHAI)
    clock = SimpleNamespace(now=lambda tz: now)
    monkeypatch.setattr(collection, "clock", lambda ctx: now)
    monkeypatch.setattr("finance_mcp.components.tushare.collection.realtime.datetime", clock)
    store = client.store
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [1]}))
    store.publish(
        roster,
        "static",
        pd.DataFrame(
            {
                "ts_code": [code, "600001.SH", "600002.SH"],
                "list_status": ["L"] * 3,
                "list_date": [DAY, None, "20240104"],
            }
        ),
    )

    async def quote(endpoint, params, fields):
        assert endpoint == api
        assert params == {"ts_code": code, "freq": "1MIN"}
        return pd.DataFrame(
            [
                {
                    "ts_code": code,
                    "trade_time": "2024-01-03 09:30:00",
                    "close": 10.5,
                    "high": 10.5,
                    "low": 10.1,
                    "open": 10.1,
                    "pre_close": 10,
                    "amount": 3,
                    "vol": 0,
                }
            ]
        )

    monkeypatch.setattr(client, "query", quote)
    manager = app.job_manager
    result = await tick(manager, job, "scheduled")
    assert result.success, result
    window = api + "_0930"
    assert [r["dataset"] for r in result.answer] == [window]
    assert result.answer[0]["missing"] == []
    assert list(store.root.rglob(f"{DAY}/info.json")) == [store.state(window, DAY) / "info.json"]


async def test_classified_auction_combines_feeds_without_overwriting(app, client):
    store = client.store
    fund, other = "530050.SH", "510300.SH"
    for name, codes in (("stock_basic", [CODE]), ("etf_basic", [fund, other])):
        store.publish(name, "static", pd.DataFrame({"ts_code": codes, "list_status": "L", "list_date": DAY}))
    args = {"dataset": "etf_auction", "partition": DAY, "view": "classified"}
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": [CODE, fund, other], "price": [9, 2, 3]}))
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    store.publish("etf_auction", DAY, pd.DataFrame({"ts_code": [other, "unknown"], "price": [4, 6]}))
    result = (await app.call("tushare_read", **args)).answer
    assert result["rows"] == [{"ts_code": fund, "price": 2}]
    assert result["partition"]["conflict_codes"] == [other]
    assert result["partition"]["unclassified"] == ["unknown"]
    assert result["partition"]["missing"] == [other]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert store.info("stk_auction", DAY)["rows"] == 3
    store.publish("etf_auction", DAY, pd.DataFrame({"ts_code": [other, fund], "price": [3, 2]}))
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    args["dataset"] = "stk_auction"
    assert (await app.call("tushare_read", **args)).answer["rows"] == [{"ts_code": CODE, "price": 9}]


async def test_unambiguous_view_filters_all_conflicts_before_paging(app, client):
    codes = [f"S{i}" for i in range(21)]
    raw = pd.DataFrame({"ts_code": codes * 2 + ["ZZ"], "trade_date": DAY, "vol": range(43)})
    client.store.publish("us_daily", DAY, raw, status="conflicted", conflict_codes=codes[:20])
    args = {"dataset": "us_daily", "partition": DAY}
    assert not (await app.call("tushare_read", **args)).success
    result = (await app.call("tushare_read", **args, view="unambiguous", limit=1)).answer
    assert result["partition"]["excluded_rows"] == 42
    assert result["rows"][0]["ts_code"] == "ZZ"
    assert not (await app.call("tushare_coverage", **args, view="unambiguous")).answer["complete"]


def test_realtime_invalid_quotes():
    from finance_mcp.components.tushare.collection.realtime import valid

    now = datetime(2024, 1, 3, 10, 0, tzinfo=SHANGHAI)
    row = {
        "ts_code": CODE,
        "time": "2024-01-03 09:35:00",
        "open": 2,
        "close": 2,
        "high": 3,
        "low": 1,
        "vol": 0,
        "amount": 0,
    }
    assert len(valid(pd.DataFrame([row]), now, [CODE])) == 1
    for bad in ({"high": 1}, {"open": 4}, {"vol": float("inf")}, {"amount": float("nan")}):
        assert valid(pd.DataFrame([row | bad]), now, [CODE]).empty


async def test_final_gap_fails_job_and_can_recover(app, client, monkeypatch):
    from finance_mcp.components.tushare.quality.minutes import SLOTS

    store = client.store
    now = datetime(2024, 1, 3, 15, 5, 1, tzinfo=SHANGHAI)
    clock = SimpleNamespace(now=lambda tz: now)
    monkeypatch.setattr(collection, "clock", lambda ctx: now)
    monkeypatch.setattr("finance_mcp.components.tushare.collection.realtime.datetime", clock)
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [1]}))
    atomic(store.state("rt_min", DAY) / "universe.json", [CODE])
    atomic(
        store.state("rt_min_daily", DAY) / "gaps.json",
        {slot: [CODE] if slot == "1500" else [] for slot in SLOTS},
    )
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    manager = app.job_manager
    job = manager.jobs["tushare_live_cron"]
    failed = await tick(manager, job.name, "scheduled")
    assert not failed.success
    report = failed.metadata["failures"][0]
    assert report["status"] == "incomplete"
    assert report["remaining"] == 1
    assert report["missing"] == [CODE]
    provider.return_value = pd.DataFrame(
        [
            {
                "ts_code": CODE,
                "time": "2024-01-03 15:00:00",
                "open": 2,
                "close": 2,
                "high": 3,
                "low": 1,
                "vol": 0,
                "amount": 0,
            }
        ]
    )
    fixed = await tick(manager, job.name, "scheduled")
    assert fixed.success
    assert fixed.answer[-1]["remaining"] == 0
    assert (await app.call("tushare_coverage", dataset="rt_min_1500", partition=DAY, view="combined")).answer[
        "complete"
    ]


@pytest.mark.parametrize(
    ("market", "code", "control"),
    [("a_stock", "601328.SH", "000001.SZ"), ("a_etf", "510300.SH", "501018.SH")],
)
async def test_shanghai_15min_retries_native_volume_and_preserves_old_revision(
    app, client, monkeypatch, market, code, control
):
    day = "20240614"
    fund = market == "a_etf"
    api = "etf_mins" if fund else "stk_mins"
    daily = "fund_daily" if fund else "daily"
    target = api + "_15min"
    store = client.store
    if fund:
        store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [code, control]}))
    info = store.publish(
        daily, day, pd.DataFrame([_daily_quote(code, day) | {"vol": 5593514.93}, _daily_quote(control, day)])
    )

    def bars(symbol, freq, total):
        frame = pd.DataFrame(
            {"trade_time": sorted(grid(day, freq)), "freq": freq, **_daily_quote(symbol, day)}
        )
        frame["vol"] = 0
        frame.loc[1, "vol"] = total
        return frame

    inflated = bars(code, "15min", 55935150200)
    untouched = bars(control, "15min", 12301)
    previous = store.publish(target, day, pd.concat([inflated, untouched]))
    args = {"dataset": target, "partition": day}
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    assert check["partition"]["missing"] == [code]
    assert check["partition"]["shanghai_volume_check"] == {
        "source": daily,
        "symbols": 1,
        "revision": info["revision"],
    }
    codes, _, checks = minutes.minute_requirements(store, market, day, "15min", {})
    cached = store.state(target, day) / "partial" / "stale.parquet"
    batches.save_batch(cached, [inflated, untouched])
    assert batches.read_batch(cached, day, "15min", codes, checks) is None
    calls = []
    fixed = False

    async def query(endpoint, params, fields, **kwargs):
        freq, symbols = params["freq"], params["ts_code"].split(",")
        if freq == "5min":
            return pd.concat([bars(c, freq, 1) for c in symbols])
        calls.append(symbols)
        if fixed and symbols == [code]:
            return bars(code, freq, 559351493)
        return pd.concat([untouched if c == control else inflated for c in symbols])

    monkeypatch.setattr(client, "query", query)
    request = {"datasets": [api], "day": day}
    assert not (await app.call("tushare_download", **request)).success
    assert store.info(target, day)["revision"] == previous["revision"]
    assert calls == [sorted([code, control]), [code]]
    fixed = True
    assert (await app.call("tushare_download", **request)).success
    assert calls[-1] == [code]
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    result = store.snapshot([target], day, day).table(target, day).to_pandas()
    assert result.groupby("ts_code").vol.sum().to_dict() == {code: 559351493, control: 12301}
    assert result.amount.eq(135).all()


def test_shanghai_volume_scope_and_daily_evidence(tmp_path):
    store = Market(tmp_path)
    day = "20240403"
    codes = ["510300.SH", "560000.SH", "588000.SH", "501018.SH", "159915.SZ", "184801.SZ"]
    rows = [_daily_quote(c, day) for c in codes]
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": codes[:-1]}))
    store.publish("fund_daily", day, pd.DataFrame(rows))
    details = {}
    _, _, volumes = minutes.minute_requirements(store, "a_etf", day, "15min", details)
    assert volumes == dict.fromkeys([*codes[:3], codes[-1]], 12300)
    assert details["expected_volume"] == {"184801.SZ": 12300}
    for freq in ["1min", "5min"]:
        assert minutes.minute_requirements(store, "a_etf", day, freq, {})[2] == {"184801.SZ": 12300}
    store.publish("daily", DAY, pd.DataFrame([_daily_quote(CODE, DAY)]))
    assert not minutes.minute_requirements(store, "a_stock", DAY, "15min", {})[2]
    row = _daily_quote(CODE, day)
    for invalid in [[row, row], [row | {"vol": None}], [row | {"trade_date": DAY}], [row | {"vol": 1.001}]]:
        store.publish("daily", day, pd.DataFrame(invalid))
        with pytest.raises(ValueError, match="daily"):
            minutes.minute_requirements(store, "a_stock", day, "15min", {})


async def test_premarket_quality_is_evidence_not_a_fill(app, client):
    store = client.store
    codes = ["FULL", "NULL", "HALT", "RESUME", "IPO", "PARTIAL", "STALE", "FUTURE", "DELISTED"]
    previous = "20231229"
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame(
            {
                "ts_code": codes,
                "list_date": [
                    DAY if c == "IPO" else "20240104" if c == "FUTURE" else previous for c in codes
                ],
                "list_status": ["L"] * 8 + ["D"],
                "delist_date": [None] * 8 + [DAY],
            }
        ),
    )
    store.publish(
        "suspend_d",
        DAY,
        pd.DataFrame(
            {
                "ts_code": ["HALT", "RESUME", "RESUME", "PARTIAL", "STALE"],
                "trade_date": DAY,
                "suspend_type": ["S", "S", "R", "S", "S"],
                "suspend_timing": [None, None, None, "09:45-10:15", None],
            }
        ),
    )
    store.publish(
        "trade_cal",
        "static",
        pd.DataFrame([{"cal_date": DAY, "exchange": "SSE", "is_open": 1, "pretrade_date": previous}]),
    )
    store.publish("daily", previous, pd.DataFrame([{"ts_code": "NULL", "trade_date": previous, "close": 12}]))
    store.publish(
        "stk_auction",
        DAY,
        pd.DataFrame(
            {
                "ts_code": ["NULL", "RESUME", "IPO"],
                "trade_date": DAY,
                "vol": [0, 120, 100],
                "pre_close": [12, 11, 10],
            }
        ),
    )
    store.publish(
        "rt_min_0930",
        DAY,
        pd.DataFrame([{"ts_code": "STALE", "trade_time": "2024-01-03 09:30:00", "vol": 120}]),
    )
    raw = pd.DataFrame(
        {
            "ts_code": ["FULL", "NULL"],
            "trade_date": DAY,
            "pre_close": [10, None],
            "up_limit": 11,
            "down_limit": 9,
        }
    )
    version = store.publish("stk_premarket", DAY, raw)["revision"]
    args = {"dataset": "stk_premarket", "partition": DAY}
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    info = check["partition"]
    assert info["missing"] == ["IPO", "PARTIAL", "RESUME", "STALE"]
    assert info["expected"] == 6
    q = info["quality"]
    assert q["suspended"] == ["HALT"]
    assert q["traded_missing"] == ["IPO", "RESUME", "STALE"]
    assert q["resumed_missing"] == ["RESUME"]
    assert q["listing_day_missing"] == ["IPO"]
    assert q["flagged"] == q["missing_fields"]["pre_close"] == q["references"] == 1
    report = (await app.call("tushare_read", **args, view="quality", offset=1, limit=1)).answer
    (row,) = report["rows"]
    assert row["quality_flags"] == ["pre_close"]
    assert row["pre_close"] is None
    assert row["reference_pre_close"] == 12
    assert row["reference_observed_at"]
    early = (
        await app.call("tushare_read", **args, view="quality", reference_as_of="2024-01-03T09:25:00+08:00")
    ).answer
    assert early["partition"]["quality"]["references"] == 0
    assert early["rows"][1]["reference_pre_close"] is None
    assert not (
        await app.call("tushare_read", **args, view="quality", reference_as_of="2024-01-03T09:25:00")
    ).success
    assert not (await app.call("tushare_read", **args, reference_as_of="2024-01-03T09:25:00+08:00")).success
    plain = (await app.call("tushare_read", **args)).answer
    assert "quality_flags" not in plain["rows"][0]
    assert plain["rows"][1]["pre_close"] is None
    assert store.info("stk_premarket", DAY)["revision"] == version
    store.publish("daily", previous, pd.DataFrame([{"ts_code": "NULL", "trade_date": previous, "close": 11}]))
    assert (await app.call("tushare_coverage", **args)).answer["partition"]["quality"]["references"] == 0


async def test_premarket_missing_dependencies_and_optional_data(app, client):
    store = client.store
    args = {"dataset": "stk_premarket", "partition": DAY}
    raw = pd.DataFrame(
        [{"ts_code": CODE, "trade_date": DAY, "pre_close": 10, "up_limit": 11, "down_limit": 9}]
    )
    store.publish("stk_premarket", DAY, raw)
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).success
    store.publish(
        "stock_basic", "static", pd.DataFrame([{"ts_code": CODE, "list_date": DAY, "list_status": "L"}])
    )
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    store.publish("stk_premarket", DAY, raw.assign(pre_close=None))
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    assert not check["partition"]["missing"]
    assert check["partition"]["quality"]["missing_fields"]["pre_close"] == 1
    assert check["partition"]["quality"]["references"] == 0


@pytest.mark.parametrize(
    "dataset", ["us_daily", "us_daily_adj", "hk_daily", "hk_daily_adj", "us_etf_daily", "index_global"]
)
async def test_price_quality_reports_before_paging_without_altering_raw(app, client, dataset):
    part = "static" if dataset == "index_global" else DAY
    args = {"dataset": dataset, "partition": part}
    df = pd.DataFrame(
        {
            "ts_code": ["AACTF", "SPX", "XIN9", "OK", "ZERO"],
            "trade_date": DAY,
            "open": [None, 10, 13, 10, 0],
            "close": [0, 7, 9, 10, 0],
            "high": [None, 12, 12, 12, 0],
            "low": [None, 8, 8, 8, 0],
            "vol": [10, 20, 30, 40, 0],
        }
    )
    info = client.store.publish(dataset, part, df)
    coverage = (await app.call("tushare_coverage", **args)).answer
    assert not coverage["complete"]
    assert coverage["partition"]["quality"] == {
        "flagged": 3,
        "incomplete_ohlc": 1,
        "zero_close": 1,
        "outside_range": 2,
    }
    result = (
        await app.call("tushare_read", **args, view="quality", limit=1, columns=["quality_flags", "close"])
    ).answer
    assert result["rows"] == [{"quality_flags": ["incomplete_ohlc", "zero_close"], "close": 0}]
    assert result["partition"]["quality"] == coverage["partition"]["quality"]
    assert "quality_flags" not in (await app.call("tushare_read", **args)).answer["rows"][0]
    assert client.store.info(dataset, part)["revision"] == info["revision"]
    client.store.publish(dataset, part, df.tail(2))
    assert (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_quality_view_excludes_conflicts_and_rejects_other_partitions(app, client):
    df = pd.DataFrame(
        {
            "ts_code": ["CRIS", "CRIS", "OK"],
            "trade_date": DAY,
            "open": 1,
            "close": 1,
            "high": 1,
            "low": 1,
            "vol": [10, 11, 12],
        }
    )
    client.store.publish("us_daily", DAY, df, status="conflicted")
    args = {"dataset": "us_daily", "partition": DAY, "view": "quality"}
    result = (await app.call("tushare_read", **args)).answer
    assert [r["ts_code"] for r in result["rows"]] == ["OK"]
    assert result["partition"]["excluded_rows"] == 2
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert not (await app.call("tushare_read", dataset="daily", partition=DAY, view="quality")).success
    custom = DAY + "-abcdef0123456789"
    client.store.publish("stk_premarket", custom, df.head(1))
    assert (await app.call("tushare_coverage", dataset="stk_premarket", partition=custom)).answer["complete"]
    assert not (
        await app.call("tushare_read", dataset="stk_premarket", partition=custom, view="quality")
    ).success


async def test_quote_refresh_tracks_new_resolved_and_revised_keys(app, client, monkeypatch):
    store = client.store
    name = "us_daily"
    old = pd.DataFrame(
        [
            {"ts_code": "CRIS", "trade_date": DAY, "adj_factor": 0.0, "pb": None, "vol": 100, "amount": 90},
            {
                "ts_code": "NXGLW",
                "trade_date": DAY,
                "adj_factor": 1.0,
                "pb": None,
                "vol": 37353,
                "amount": 99.6,
            },
            {"ts_code": "OLD", "trade_date": DAY, "adj_factor": 1.0, "pb": None, "vol": 1, "amount": 2},
        ]
    )
    initial = store.publish(name, DAY, old)
    snapshot = store.snapshot([name])
    new = pd.concat(
        [
            old.iloc[:1],
            old.iloc[:1].assign(adj_factor=None, pb=0.11),
            old.iloc[1:2].assign(vol=32350, amount=88.3),
            old.iloc[2:].assign(ts_code="NEW"),
        ],
        ignore_index=True,
    )
    req = {"datasets": [name], "day": DAY}

    async def collect(df):
        monkeypatch.setattr(client, "fetch", AsyncMock(return_value=df))
        result = await app.call("tushare_download", **req)
        assert result.success, result
        return result.answer[0]

    updated = await collect(new)
    assert updated["status"] == "conflicted"
    stats = updated["refresh"]
    assert stats["previous_revision"] == initial["revision"]
    assert stats["new_conflicts"] == 1
    assert stats["new_conflicts_sample"] == [{"ts_code": "CRIS", "trade_date": DAY}]
    assert stats["changed_fields"] == {"vol": 1, "amount": 1}
    assert stats["revised_keys"] == 1
    assert stats["added_keys"] == stats["removed_keys"] == 1
    assert stats["removed_keys_sample"][0]["ts_code"] == "OLD"
    assert snapshot.table(name, DAY).height == 3
    repeat = await collect(new.iloc[::-1])
    assert not repeat["changed"]
    assert repeat["refresh"] == stats
    current = await collect(new.drop(index=1))
    assert current["refresh"]["resolved_conflicts"] == 1
    assert not current["refresh"]["new_conflicts"]
    assert "status" not in current
    assert len(list(store.file(name, DAY).parent.glob("*.before-*.parquet"))) == 2


def test_refresh_ignores_row_order_and_distinguishes_deleted_conflict(tmp_path):
    store = Market(tmp_path)
    table = pd.DataFrame(
        {
            "ts_code": ["X", "X", "Y", "Z"],
            "trade_date": DAY,
            "vol": [1, 2, 3, 4],
            "amount": [None, None, None, 0],
        }
    )
    store.publish("us_daily", DAY, table, status="conflicted")
    stats = store.publish("us_daily", DAY, table.iloc[::-1], status="conflicted")["refresh"]
    assert stats["revised_keys"] == stats["new_conflicts"] == stats["resolved_conflicts"] == 0
    stats = store.publish("us_daily", DAY, table.tail(2).assign(amount=[0, None]))["refresh"]
    assert stats["removed_keys"] == 1
    assert not stats["resolved_conflicts"]
    assert stats["revised_keys"] == 2
    assert stats["changed_fields"] == {"amount": 2}
    path = store.file("us_daily", DAY)
    path.write_bytes(b"bad")
    with pytest.raises(ValueError, match="corrupt"):
        store.publish("us_daily", DAY, table)
    assert path.read_bytes() == b"bad"


def test_premarket_only_reads_authorized_inputs(tmp_path, monkeypatch):
    from finance_mcp.components.tushare.quality.partition import inspect_partition

    store = Market(tmp_path)
    row = pd.DataFrame(
        [{"ts_code": CODE, "trade_date": DAY, "pre_close": None, "up_limit": 12, "down_limit": 9}]
    )
    info = store.publish("stk_premarket", DAY, row)
    store.publish(
        "stock_basic", "static", pd.DataFrame([{"ts_code": CODE, "list_date": DAY, "list_status": "L"}])
    )
    original = store.info

    def authorized(name, *args):
        assert name in {"stock_basic", "stk_premarket"}
        return original(name, *args)

    monkeypatch.setattr(store, "info", authorized)
    check, _ = inspect_partition(store, "stk_premarket", DAY, info, None, {"stock_basic"})
    assert check["quality"]["references"] == 0
    assert set(check["quality"]["sources"]) == {"stock_basic"}


async def test_quality_distinguishes_literal_na_and_missing_symbol(app, client):
    data = pd.DataFrame(
        {"ts_code": ["NA", None], "trade_date": DAY, "open": 1, "close": 1, "high": 1, "low": 1, "vol": 2}
    )
    client.store.publish("us_daily", DAY, data)
    args = {"dataset": "us_daily", "partition": DAY, "view": "quality"}
    report = (await app.call("tushare_read", **args)).answer
    assert report["partition"]["quality"]["missing_key"] == 1
    assert report["rows"][0]["ts_code"] == "NA"
    assert report["rows"][0]["quality_flags"] == []
    assert report["rows"][1]["quality_flags"] == ["missing_key"]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_shifted_index_restarts_only_the_current_code(client, monkeypatch):
    def response(*days, more=False):
        return {
            "code": 0,
            "data": {
                "fields": ["ts_code", "trade_date"],
                "items": [["IXIC", d] for d in days],
                "has_more": more,
            },
        }

    shifted = [response("20240102", "20240101", more=True), response("20240102")]
    provider = AsyncMock(
        side_effect=[*shifted, response(DAY, "20240102", more=True), response("20240102", "20240101")]
    )
    monkeypatch.setattr(tushare, "request", provider)
    sleep = AsyncMock()
    monkeypatch.setattr(tushare.asyncio, "sleep", sleep)
    frame = await client.fetch("index_global", {"ts_code": "IXIC"})
    assert frame.trade_date.tolist() == [DAY, "20240102", "20240101"]
    assert [c.kwargs["json"]["params"]["offset"] for c in provider.await_args_list] == [0, 1, 0, 1]
    sleep.assert_awaited_once_with(2)
    provider.reset_mock()
    provider.side_effect = shifted * 3
    with pytest.raises(ValueError, match="Changed Tushare page boundary"):
        await client.fetch("index_global", {"ts_code": "IXIC"})
    assert provider.await_count == 6
    provider.reset_mock()
    provider.side_effect = shifted
    with pytest.raises(ValueError, match="Changed Tushare page boundary"):
        await client.fetch("us_daily", {"ts_code": "IXIC"})
    assert provider.await_count == 2


async def test_consensus_is_strict_per_field_and_exchange(app, client):
    raw = pd.DataFrame(
        {
            "ts_code": ["B", "A", "A", "A"],
            "trade_date": DAY,
            "exchange": ["X", "Y", "X", "X"],
            "close": [8, 3, 2, 2],
            "vol": [4, 1, 1, 2],
            "pb": [None, 0, 11, None],
            "pe": [None, 1, None, 12],
        }
    )
    name = "us_adjfactor"
    rev = client.store.publish(name, DAY, raw, status="conflicted")["revision"]
    args = {"dataset": name, "partition": DAY, "view": "consensus"}
    result = (await app.call("tushare_read", **args, limit=1)).answer
    assert result["partition"]["raw_rows"] == 4
    assert result["partition"]["rows"] == 3
    assert result["partition"]["disputed_keys"] == 1
    assert result["rows"] == [
        {
            "ts_code": "A",
            "trade_date": DAY,
            "exchange": "X",
            "close": 2,
            "vol": None,
            "pb": None,
            "pe": None,
            "conflict_fields": ["vol", "pb", "pe"],
        }
    ]
    rest = (
        await app.call("tushare_read", **args, offset=1, columns=["close", "pb", "conflict_fields"])
    ).answer["rows"]
    assert rest == [
        {"close": 3, "pb": 0, "conflict_fields": []},
        {"close": 8, "pb": None, "conflict_fields": []},
    ]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert client.store.info(name, DAY)["revision"] == rev
    assert not (await app.call("tushare_read", dataset=name, partition=DAY)).success
    assert not (await app.call("tushare_read", dataset="daily", partition=DAY, view="consensus")).success
    client.store.publish(name, DAY, raw.assign(exchange=None))
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_premarket_share_change_and_dated_resumption_evidence(app, client):
    store = client.store
    prev = "20240102"
    store.publish(
        "trade_cal", "static", pd.DataFrame([{"cal_date": DAY, "pretrade_date": prev, "is_open": 1}])
    )
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame(
            {"ts_code": ["A", "B", "R", "IPO"], "list_date": [prev, prev, prev, DAY], "list_status": "L"}
        ),
    )
    store.publish("suspend_d", DAY, pd.DataFrame({"ts_code": ["R"], "suspend_type": "R"}))
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": ["R", "A"], "pre_close": [11, 12], "vol": 1}))
    store.publish("daily", DAY, pd.DataFrame({"ts_code": ["R"], "pre_close": [11], "vol": 1}))
    store.publish("daily", prev, pd.DataFrame({"ts_code": ["A"], "close": 12}))
    store.publish(
        "stk_premarket", prev, pd.DataFrame({"ts_code": ["A", "B"], "total_share": 5, "float_share": 4})
    )
    raw = pd.DataFrame(
        {
            "ts_code": ["A", "B", "IPO"],
            "trade_date": DAY,
            "total_share": 5,
            "float_share": [5, 4, 2],
            "pre_close": None,
            "up_limit": 11,
            "down_limit": 9,
        }
    )
    store.publish("stk_premarket", DAY, raw)
    args = {"dataset": "stk_premarket", "partition": DAY, "view": "quality"}
    result = (await app.call("tushare_read", **args)).answer
    q = result["partition"]["quality"]
    assert result["partition"]["missing"] == ["R"]
    assert q["pre_close_contexts"] == {"share_change": 1, "unknown": 1, "listing": 1}
    assert q["post_close_references"]["R"]["reference_pre_close"] == 11
    assert result["rows"][0]["changed_shares"] == ["float_share"]
    assert result["rows"][0]["reference_pre_close"] == 12
    assert len(result["rows"]) == 3
    assert all(r["pre_close"] is None for r in result["rows"])
    early = (await app.call("tushare_read", **args, reference_as_of="2024-01-03T09:25:00+08:00")).answer
    assert not early["partition"]["quality"]["post_close_references"]
    assert early["rows"][0]["pre_close_context"] == "unknown"
    store.publish("daily", DAY, pd.DataFrame({"ts_code": ["R"], "pre_close": [10], "vol": 1}))
    assert not (await app.call("tushare_read", **args)).answer["partition"]["quality"][
        "post_close_references"
    ]


@pytest.mark.parametrize("step", [1, 5, 15])
def test_reviewed_etf_tail_is_specific_to_unchanged_references_and_bars(tmp_path, step):
    store = Market(tmp_path / "data")
    day, following, code = "20200225", "20200226", "184801.SZ"
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["160641.SZ"]}))
    daily = pd.DataFrame(
        [
            {
                "ts_code": code,
                "trade_date": day,
                "pre_close": 91.898,
                "open": 91.8,
                "high": 91.974,
                "low": 91.8,
                "close": 91.936,
                "vol": 270.0,
                "amount": 2479.257,
            }
        ]
    )
    rev = store.publish("fund_daily", day, daily)["revision"]
    freq = f"{step}min"

    def units():
        return minutes.minute_requirements(store, "a_etf", day, freq, {})[2][code]

    assert units() == 27000
    next_quote = daily.assign(trade_date=following, pre_close=91.816)
    store.publish("fund_daily", following, next_quote)
    details = {}
    codes, _, volumes = minutes.minute_requirements(store, "a_etf", day, freq, details)
    assert codes == [code]
    assert volumes == {code: 28100}
    assert details["volume_exception"]["daily_revision"] == rev
    bars = pd.DataFrame(
        {
            "ts_code": code,
            "trade_time": sorted(grid(day, freq)),
            "freq": freq,
            "open": 91.936,
            "high": 91.95,
            "low": 91.8,
            "close": 91.936,
            "vol": 0,
            "amount": 0.0,
        }
    )
    bars.loc[1, ["vol", "amount"]] = [27000, 2479257.50]
    bars.loc[len(bars) - 1, ["close", "vol", "amount"]] = [91.816, 1100, 101033.4]
    assert not minute_gaps(bars.iloc[::-1], day, freq, codes, volumes, details["volume_exception"])
    for field, value in (("vol", 1099), ("amount", 101034), ("close", 91.82)):
        bad = bars.copy()
        bad.loc[len(bars) - 1, field] = value
        assert minute_gaps(bad, day, freq, codes, volumes, details["volume_exception"]) == [code]
    name = f"etf_mins_{freq}"
    info = store.publish(name, day, bars, **details)
    assert not minutes.minute_coverage(store, "a_etf", name, day, info)["missing"]
    store.publish("fund_daily", day, daily.assign(amount=2479.258))
    assert units() == 27000
    with pytest.raises(ValueError, match="Changed fund_daily reference"):
        minutes.check_tail_revisions(store, details["volume_exception"])
    check = minutes.minute_coverage(store, "a_etf", name, day, info)
    assert check["missing"] == [code]
    assert "volume_exception" not in check
    store.publish("fund_daily", day, daily)
    store.publish("fund_daily", following, next_quote.assign(pre_close=91.936))
    assert units() == 27000
    assert (store.info("fund_daily", day) or {})["revision"] == rev
    # A revised daily matching the minute volume must not re-enable T33 by coincidence.
    store.publish("fund_daily", day, daily.assign(vol=281.0))
    corrected = store.publish(name, day, bars.assign(amount=0.0))
    ordinary = minutes.minute_coverage(store, "a_etf", name, day, corrected)
    assert not ordinary["missing"]
    assert "volume_exception" not in ordinary


async def test_scheduled_factor_waits_only_until_final_poll(app, client, monkeypatch):
    store = client.store
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": ["20240102", DAY], "is_open": 1}))

    async def empty_except_limit(name, *args, **kwargs):
        if name == "stk_limit":
            return pd.DataFrame({"ts_code": [CODE], "trade_date": DAY})
        return pd.DataFrame()

    monkeypatch.setattr(client, "fetch", empty_except_limit)
    manager = app.job_manager
    job = "tushare_open_cron"
    early = await tick(manager, job, due="2024-01-03T09:00:00+08:00")
    assert early.success
    assert early.answer[0]["status"] == "pending"
    assert early.answer[0]["retry_at"] == "2024-01-03T09:05:00+08:00"
    assert not store.info("adj_factor", DAY)
    assert not (await app.call("tushare_download", datasets=["adj_factor"], day=DAY)).success
    store.publish("stk_premarket", DAY, pd.DataFrame({"ts_code": [CODE, "000001.SZ"], "trade_date": DAY}))

    async def partial(name, *args, **kwargs):
        if name in {"adj_factor", "stk_limit"}:
            return pd.DataFrame({"ts_code": [CODE], "trade_date": DAY, "adj_factor": 1})
        return pd.DataFrame()

    monkeypatch.setattr(client, "fetch", partial)
    waiting = await tick(manager, job, due="2024-01-03T09:20:00+08:00")
    assert waiting.success
    assert waiting.answer[0]["missing"] == ["000001.SZ"]
    assert not (await tick(manager, job, due="2024-01-03T09:25:00+08:00")).success
    assert not store.info("adj_factor", DAY)
    monkeypatch.setattr(client, "fetch", empty_except_limit)
    assert not (await tick(manager, job, due="2024-01-03T09:25:00+08:00")).success


async def test_late_etf_shares_only_refresh_missing_session_once(app, client, monkeypatch):
    store = client.store
    prev = "20240102"
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [prev, DAY], "is_open": 1}))
    shares = pd.DataFrame(
        {"ts_code": ["510000.SH", "159001.SZ"], "trade_date": prev, "exchange": ["SSE", "SZSE"]}
    )
    requested = []

    async def fetch(name, args, **kwargs):
        if name in {"adj_factor", "stk_limit"}:
            return pd.DataFrame({"ts_code": [CODE], "trade_date": DAY, "adj_factor": 1})
        if name == "etf_share_size":
            requested.append(args)
            return shares.iloc[: len(requested)]
        return pd.DataFrame()

    monkeypatch.setattr(client, "fetch", fetch)

    async def check():
        return await tick(app.job_manager, "tushare_open_cron", due="2024-01-03T09:15:00+08:00")

    early = await check()
    assert early.success
    assert early.answer[-1]["status"] == "pending"
    assert early.answer[-1]["retry_at"] == "2024-01-03T16:00:00+08:00"
    assert not store.info("etf_share_size", prev)
    assert (await check()).success
    assert store.info("etf_share_size", prev)["rows"] == 2
    assert (await check()).success
    assert requested == [{"trade_date": prev}] * 2


def test_publication_deadlines_follow_the_local_calendar(tmp_path):
    store = Market(tmp_path / "data")
    now = datetime(2026, 12, 18, 9, 0, tzinfo=SHANGHAI)
    store.publish(
        "trade_cal",
        "static",
        pd.DataFrame({"cal_date": ["20261218", "20261219", "20261220", "20261221"], "is_open": [1, 0, 0, 1]}),
    )
    retry = schedule.publication_retry
    assert retry(store, "etf_share_size", "close", "20261218", now.replace(hour=22)) == now.replace(
        day=21, minute=15
    )
    assert retry(store, "etf_share_size", "close", "20261217", now.replace(hour=16)) is None
    assert retry(store, "us_daily", "us_close", "20261217", now) == now.replace(hour=15, minute=10)
    assert retry(store, "us_daily", "us_close", "20261217", now.replace(hour=15, minute=10)) is None
    saturday = now.replace(day=19)
    assert retry(store, "us_daily", "us_close", "20261218", saturday) == saturday.replace(hour=10)
    assert retry(store, "us_daily", "us_close", "20261218", saturday.replace(hour=11)) is None
    assert retry(store, "us_daily", "us_close", "20261216", now) is None


async def test_fund_tail_references_preserve_sources_and_require_confirmation(app, client):
    name, day, code = "fund_daily", "20200225", "159001.SZ"
    st = client.store

    def daily(date, pre=10.0):
        return pd.DataFrame(
            {
                "ts_code": [code],
                "trade_date": date,
                "vol": 229.0,
                "amount": 229.0,
                "pre_close": pre,
                "open": 10.0,
                "high": 10.0,
                "low": 10.0,
                "close": 10.0,
            }
        )

    version = st.publish(name, day, daily(day))["revision"]
    for later in ("20200226", "20200227", "20200228"):
        st.publish(name, later, daily(later))
    for step in (1, 5, 15):
        freq = f"{step}min"
        times = sorted(grid(day, freq))
        bars = pd.DataFrame(
            {
                "ts_code": code,
                "trade_time": times,
                "freq": freq,
                "open": 10.0,
                "low": 10.0,
                "high": 10.0,
                "close": 10.0,
                "vol": [100] + [step * 100] * (len(times) - 1),
            }
        )
        bars["amount"] = bars.vol * 10.0
        st.publish("etf_mins_" + freq, day, bars.iloc[::-1])
    args = {"dataset": name, "partition": day, "view": "quality"}

    async def read(**kwargs):
        result = await app.call("tushare_read", **args, **kwargs)
        assert result.success, result.metadata
        return result.answer["rows"][0]

    for job in ("tushare_read", "tushare_coverage"):
        assert not app.config.jobs[job].expose
    row = await read()
    assert row["quality_flags"] == ["daily_volume_short"]
    assert row["cutoff_evidence"] == "through_1448"
    assert row["vol"] == 229
    assert row["reference_vol"] == 241
    assert row["reference_amount"] == 241
    assert row["reference_close"] == 10
    assert row["next_trade_date"] == "20200226"
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_coverage", dataset=name, partition=day)).answer["complete"]
    assert (
        "reference_close"
        not in (await app.call("tushare_read", dataset=name, partition=day)).answer["rows"][0]
    )
    assert st.info(name, day)["revision"] == version
    assert not (await app.call("tushare_read", dataset=name, partition="20200226", view="quality")).success
    early = await read(reference_as_of="2020-02-25T15:00:00+08:00")
    assert early["reference_close"] is None
    assert early["cutoff_evidence"] is None
    coverage = await app.call("tushare_coverage", **args, reference_as_of="2020-02-25T15:00:00+08:00")
    assert coverage.answer["partition"]["quality"]["withheld"]
    assert not coverage.answer["complete"]
    assert (await read(reference_as_of=row["reference_observed_at"]))["reference_close"] == 10.0
    st.publish(name, day, daily(day).assign(vol=241.0, amount=241.0, close=9.9))
    same_volume = await read()
    assert same_volume["quality_flags"] == ["daily_close_mismatch", "unconfirmed_amount"]
    assert same_volume["reference_amount"] is None
    assert same_volume["reference_close"] == 10.0
    st.publish(name, day, daily(day))
    st.publish(name, "20200226", daily("20200226", 9.0))
    assert (await read())["reference_close"] is None
    st.publish(name, "20200226", daily("20200226").assign(ts_code="B.SZ"))
    assert (await read())["next_trade_date"] == "20200227"
    st.publish(name, day, daily(day).assign(vol=229.5, amount=229.5))
    assert (await read())["cutoff_evidence"] == "within_1449"
    st.publish(name, day, daily(day).assign(vol=229.5, amount=291.0))
    uncertain = await read()
    assert uncertain["reference_amount"] is None
    assert uncertain["reference_close"] == 10
    shifted = bars.copy()
    shifted.loc[[1, 2], "vol"] = [1400, 1600]
    st.publish("etf_mins_15min", day, shifted)
    assert (await read())["reference_vol"] is None
    st.publish("etf_mins_15min", day, bars.iloc[1:])
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
