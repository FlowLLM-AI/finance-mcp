"""Test local publication and real Job dispatch without a provider account."""

import csv
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from flowllm.services import Access

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.components import Tushare
from finance_mcp.components.tushare import component as tushare
from finance_mcp.components.tushare.api import API_REGISTRY, CATALOG
from finance_mcp.components.tushare.fields import DAILY_FIELDS
from finance_mcp.components.tushare.store import SHANGHAI
from finance_mcp.steps.tushare import base, schedule
from finance_mcp.steps.tushare.download import validate
from finance_mcp.steps.tushare.minutes import grid, minute_gaps
from finance_mcp.steps.tushare.realtime import Realtime

DAY = "20240103"
CODE = "600000.SH"


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOWLLM_TOKEN", raising=False)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    monkeypatch.setenv("TUSHARE_RPM", "60000")
    async with FinanceMcpApp(workspace_dir=str(tmp_path)) as instance:
        yield instance


@pytest.fixture
async def client(app) -> Tushare:
    return await app.graph.get("tushare", "default")


def page(fields, row, more=False):
    return {"code": 0, "data": {"fields": list(fields), "items": [row], "has_more": more}}


async def test_component_isolation(client, tmp_path, monkeypatch):
    monkeypatch.setattr(tushare, "time", SimpleNamespace(time=lambda: 100.0))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    monkeypatch.setenv("TUSHARE_RPM", "60")
    async with FinanceMcpApp(workspace_dir=str(tmp_path / "other")) as other:
        second = await other.graph.get("tushare", "default")
        assert second.store.root != client.store.root
        await client.query("daily", {})
        await client.query("rt_k", {})
        await second.query("daily", {})
        assert client._claim("test", "daily", 1) == 0
        assert client._claim("test", "daily", 1) == 1
        assert second._claim("test", "daily", 1) == 0


async def test_catalog_and_permissions(app, monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(tushare, "request", provider)
    assert not app.registry.backends("task")
    public = app.job_manager.public(Access(app).authenticate({}, "http"))
    assert "tushare_catalog" in public
    assert not {"tushare_download", "tushare_read", "tushare_realtime", "tushare_coverage"} & public.keys()
    assert API_REGISTRY.keys() <= CATALOG.keys()
    assert all(name not in CATALOG for name in ["p_save", "p_delete"])
    for req in [
        {"datasets": ["daily", "../x"]},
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
    provider.assert_awaited_once_with(name, {"list_status": "UN"}, fields, paginated=False)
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


async def test_index_codes_from_preset_and_workspace(client, tmp_path, monkeypatch):
    original_codes = client.index_codes.copy()
    assert original_codes.keys() == {"a_index", "global"}
    codes = {"a_index": ["000016.SH", "000688.SH", "000016.SH"], "global": ["HSI"]}
    components = {"tushare": {"default": {"index_codes": codes}}}
    async with FinanceMcpApp(workspace_dir=str(tmp_path / "custom"), components=components) as service:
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
    provider.assert_awaited_once_with(name, {"ts_code": "000016.SH"}, (), paginated=True)
    assert client.store.info(name) == original


@pytest.mark.parametrize(
    "groups", [{"a_index": []}, {"global": "SPX"}, {"a_index": ["  "]}, {"other": ["A"]}]
)
def test_invalid_index_codes(groups):
    with pytest.raises(ValueError, match="index_codes"):
        Tushare(index_codes=groups)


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
def test_live_archive_isolates_snapshots_minutes_repairs_and_queries(tmp_path, market, prefix):
    store = Market(tmp_path)
    root = tmp_path / market / "realtime" / DAY
    paths = {
        f"{prefix}_k_0930": root / f"{prefix}_k.parquet",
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
    with pytest.raises(ValueError, match="0930"):
        store.file(f"{prefix}_k_0945", DAY)


@pytest.mark.parametrize(
    ("dataset", "mode"), [("rt_k_0930", "snapshot"), ("rt_min_0930", "feed"), ("rt_min_daily_0930", "repair")]
)
def test_pinned_live_partition_survives_layout_change(tmp_path, dataset, mode):
    store = Market(tmp_path)
    store.publish(dataset, DAY, pd.DataFrame({"value": [1]}))
    snapshot = store.snapshot([dataset])
    legacy = tmp_path / "a_stock" / "realtime" / DAY / mode / "1min/0930_data.parquet"
    legacy.parent.mkdir(parents=True)
    store.file(dataset, DAY).rename(legacy)
    assert snapshot.table(dataset, DAY)["value"].to_list() == [1]
    legacy.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="Corrupt"):
        snapshot.path(dataset, DAY)


async def test_live_window(app, client, monkeypatch):
    store = client.store
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame({"ts_code": [CODE, "800000.BJ", "600001.SH"], "list_status": ["L", "L", "UN"]}),
    )
    row = {"ts_code": CODE, "trade_time": "2024-01-03 09:45:00", "close": 11.0, "amount": 100.0, "vol": 10.0}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    step = Realtime(None, tushare=client, market="a_stock")
    step.day = DAY
    deadline = datetime(2024, 1, 3, 9, 45, 57, tzinfo=SHANGHAI)
    monkeypatch.setattr(
        "finance_mcp.steps.tushare.realtime.datetime",
        SimpleNamespace(now=lambda tz: datetime(2024, 1, 3, 9, 45, 1, tzinfo=tz)),
    )
    assert (await step.poll("rt_min", "0945", [CODE], deadline))[0]["dataset"] == "rt_min_0945"
    assert not await step.poll("rt_min", "0945", [CODE], deadline)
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
        "tushare_open_cron": {
            "enabled": True,
            "cron_steps": [
                {
                    "backend": "tushare_download",
                    "tushare": "default",
                    "batch": {"datasets": ["stk_limit"], "day": DAY},
                }
            ],
        }
    }
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs=config) as service:
        client = await service.graph.get("tushare", "default")
        monkeypatch.setattr(client, "query", provider)
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs["tushare_open_cron"], "scheduled")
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


@pytest.mark.parametrize("etf", [False, True])
async def test_minute_retry_reuses_only_complete_batches(app, client, tmp_path, monkeypatch, etf):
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

    async def download(endpoint, params, fields, *, guard=None):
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

    monkeypatch.setattr(client, "query", download)
    dataset = "etf_mins_1min" if etf else "stk_mins_1min"
    params = {"datasets": [dataset], "day": DAY}
    assert not (await app.call("tushare_download", **params)).success
    assert store.info(dataset, DAY) is None
    result = await app.call("tushare_download", **params)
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
        result = await manager.scheduled(job, "scheduled")
        assert result.success
        assert result.answer == []
        assert result.metadata["skipped"] == "missing_tushare_token"
    provider.assert_not_awaited()
    assert not (tmp_path / "resource/tushare").exists()


def test_tushare_preset_with_operations():
    _, settings, _ = FinanceMcpApp.plan(
        {"presets": ["tushare", "operations"], "jobs": {"tushare_live_cron": {"enabled": False}}},
        managed=True,
    )
    assert {"tushare_download", "machine_status", "news_read"} <= settings.jobs.keys()
    assert settings.jobs["tushare_download"].requires_auth
    assert settings.jobs["tushare_daily_cron"].enabled
    assert settings.jobs["tushare_daily_cron"].cron_steps
    assert not settings.jobs["tushare_live_cron"].enabled


async def test_custom_resource_dir(tmp_path, monkeypatch):
    provider = AsyncMock(
        return_value=pd.DataFrame({"ts_code": [CODE], "trade_date": [DAY], "adj_factor": [1.1]})
    )
    async with FinanceMcpApp(workspace_dir=str(tmp_path), resource_dir="data/feeds") as service:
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
    assert len(CATALOG) == 287
    for name, meta in CATALOG.items():
        spec = API_REGISTRY.get(name)
        assert meta["params"]
        assert "token" not in meta["params"]
        if spec:
            assert not spec.date_param or spec.date_param in meta["params"]
            continue
        job = "tushare_realtime" if meta["live"] else "tushare_download"
        response = await app.call(job, datasets=[name])
        assert response.success, (name, response)
        assert provider.call_args.args[0] == name


async def test_malformed_page(app, monkeypatch):
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value={"code": 0, "data": None}))
    result = await app.call("tushare_download", datasets=["daily"], day=DAY)
    assert not result.success
    assert "Malformed" in result.metadata["failures"][0]["error"]


@pytest.mark.parametrize("etf", [False, True])
async def test_opening_snapshot_requires_timestamp(client, monkeypatch, etf):
    store = client.store
    code = "510300.SH" if etf else CODE
    store.publish(
        "etf_basic" if etf else "stock_basic",
        "static",
        pd.DataFrame({"ts_code": [code], "list_status": ["L"]}),
    )
    now = datetime(2024, 1, 3, 9, 31, tzinfo=SHANGHAI)
    row = {"ts_code": code, "open": 10, "pre_close": 9, "trade_time": "2024-01-02 15:00:00"}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    from finance_mcp.steps.tushare.realtime import valid

    assert valid(pd.DataFrame([row]), now, [code], True).empty
    monkeypatch.setattr("finance_mcp.steps.tushare.realtime.datetime", SimpleNamespace(now=lambda tz: now))
    provider.return_value = pd.DataFrame([{**row, "trade_time": "2024-01-03 09:30:04"}])
    step = Realtime(None, tushare=client, market="a_etf" if etf else "a_stock")
    step.day = DAY
    api = "rt_etf_k" if etf else "rt_k"
    result = await step.poll(api, "0930", [code], now.replace(minute=32), opening=True)
    assert result[0]["dataset"] == api + "_0930"
    assert "trade_time" in provider.call_args.args[2]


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
    monkeypatch.setattr(schedule, "asyncio", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    await schedule.guard(client.store, name, {"trade_date": DAY})
    waits = [c.args[0] for c in sleep.await_args_list if c.args[0] > 0]
    assert waits == ([(now.replace(hour=15, minute=10) - now).total_seconds()] if pause else [])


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


async def test_us_financial_schedule(tmp_path, monkeypatch):
    from unittest.mock import ANY

    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    job = "tushare_us_financial_cron"
    now = datetime(2026, 12, 19, 15, 15, tzinfo=SHANGHAI)
    monkeypatch.setattr(base, "datetime", SimpleNamespace(now=lambda tz: now))
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        client = await service.graph.get("tushare", "default")
        client.store.publish("us_basic", "static", pd.DataFrame({"ts_code": ["AAPL", "AAPL"]}))
        provider = AsyncMock(return_value=pd.DataFrame())
        monkeypatch.setattr(client, "query", provider)
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs[job], "scheduled")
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
        {"cal_date": dates.strftime("%Y%m%d"), "is_open": (dates.day_of_week < 5).astype(int)}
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


async def test_cold_start_repairs_only_missing_and_skips_halts(client, monkeypatch):
    store = client.store
    halted = "600001.SH"
    store.publish(
        "suspend_d", DAY, pd.DataFrame({"ts_code": [halted], "suspend_type": ["S"], "suspend_timing": [None]})
    )
    store.publish("rt_min_0931", DAY, pd.DataFrame({"ts_code": [CODE]}), missing=[halted])
    step = Realtime(None, tushare=client, market="a_stock")
    step.day = DAY
    now = datetime(2024, 1, 3, 9, 33, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr("finance_mcp.steps.tushare.realtime.datetime", SimpleNamespace(now=lambda tz: now))
    data = pd.DataFrame(
        [
            {"code": CODE, "time": f"2024-01-03 09:{minute}:00", "close": 10, "vol": 2, "amount": 20}
            for minute in (30, 31, 32, 33)
        ]
    )
    provider = AsyncMock(return_value=data)
    monkeypatch.setattr(client, "query", provider)
    result = await step.repair("rt", "0933", [CODE, halted], now.replace(second=55))
    assert result[0]["rows"] == 2
    provider.assert_awaited_once_with("rt_min_daily", {"ts_code": CODE, "freq": "1MIN"}, ())
    assert not await step.repair("rt", "0933", [CODE, halted], now.replace(second=55))
    assert provider.await_count == 1
    assert store.snapshot(["rt_min_daily_0933"]).table("rt_min_daily_0933", DAY)["slot"].to_list() == [
        "0930",
        "0932",
    ]


async def test_repeated_repair_keeps_previous_symbols(client, monkeypatch):
    step = Realtime(None, tushare=client, market="a_stock")
    step.day = DAY
    now = datetime(2024, 1, 3, 9, 31, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr("finance_mcp.steps.tushare.realtime.datetime", SimpleNamespace(now=lambda tz: now))
    codes = [CODE, "600001.SH"]
    for code in codes:
        data = pd.DataFrame(
            [{"code": code, "time": "2024-01-03 09:30:00", "close": 10, "vol": 2, "amount": 20}]
        )
        monkeypatch.setattr(client, "query", AsyncMock(return_value=data))
        await step.repair("rt", "0931", codes, now.replace(second=55))
    name = "rt_min_daily_0931"
    assert client.store.snapshot([name]).table(name, DAY)["ts_code"].to_list() == codes


async def test_realtime_complete_day_has_no_repairs(client, monkeypatch):
    from finance_mcp.steps.tushare.realtime import SLOTS
    from finance_mcp.utils.files import atomic

    step = Realtime(None, tushare=client, market="a_stock")
    step.day = DAY
    provider = AsyncMock()
    monkeypatch.setattr(client, "query", provider)
    gaps = client.store.state("rt_min_daily", DAY) / "gaps.json"
    atomic(gaps, {slot: [] for slot in SLOTS})
    now = datetime.now(SHANGHAI)
    [report] = await step.repair("rt", "1505", [CODE], now + timedelta(minutes=1))
    assert report["status"] == "reconciled"
    assert report["remaining"] == 0
    provider.assert_not_called()


async def test_real_http_retry_gate(client, monkeypatch):
    import httpx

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
            return pd.DataFrame({"ts_code": [CODE], "trade_date": [params["trade_date"]]})
        return pd.DataFrame()

    provider = AsyncMock(side_effect=query)
    monkeypatch.setattr(client, "query", provider)
    for offset in range(121):
        now = monday + timedelta(minutes=offset)
        if not croniter.match(job.config.cron, now):
            continue
        provider.reset_mock()
        result = await manager.scheduled(job, "scheduled", now.isoformat())
        assert result.success, result.metadata
        requests = {call.args[0]: call.args[1]["trade_date"] for call in provider.await_args_list}
        expected = {}
        if now.hour == 9 and now.minute <= 25:
            expected = dict.fromkeys(schedule.PREOPEN, "20261221")
        if offset in (35, 65):
            expected["margin_detail"] = "20261218"
        assert requests == expected
        assert {item["dataset"]: item["day"] for item in result.answer} == expected
    assert all(croniter.match(job.config.cron, monday + timedelta(minutes=m)) for m in (35, 65))
    # A missing premarket table must not suppress the previous session's refresh.
    provider.reset_mock()
    provider.side_effect = None
    provider.return_value = pd.DataFrame()
    failed = await manager.scheduled(job, "scheduled", monday.replace(hour=9, minute=5).isoformat())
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


async def test_scheduled_live_open_keeps_two_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    now = datetime(2024, 1, 3, 9, 30, 6, tzinfo=SHANGHAI)
    clock = SimpleNamespace(now=lambda tz: now)
    monkeypatch.setattr(base, "datetime", clock)
    monkeypatch.setattr("finance_mcp.steps.tushare.realtime.datetime", clock)
    job = "tushare_live_cron"
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        client = await service.graph.get("tushare", "default")
        store = client.store
        store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [1]}))
        store.publish(
            "stock_basic",
            "static",
            pd.DataFrame(
                {
                    "ts_code": [CODE, "600001.SH", "600002.SH"],
                    "list_status": ["L"] * 3,
                    "list_date": [DAY, None, "20240104"],
                }
            ),
        )

        async def quote(api, params, fields):
            assert api in {"rt_min", "rt_k"}
            return pd.DataFrame(
                [
                    {
                        "ts_code": CODE,
                        "trade_time": "2024-01-03 09:30:00",
                        "close": 10.5,
                        "open": 10.1,
                        "pre_close": 10,
                        "amount": 3,
                        "vol": 1,
                    }
                ]
            )

        monkeypatch.setattr(client, "query", quote)
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs[job], "scheduled")
        assert result.success, result
        assert {r["dataset"] for r in result.answer} == {"rt_min_0930", "rt_k_0930"}
        assert store.file("rt_min_0930", DAY) != store.file("rt_k_0930", DAY)
