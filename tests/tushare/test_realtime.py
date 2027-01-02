"""Validate intraday windows, published rosters and auction views."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic
from finance_mcp.plugins.finance.data.tushare.collection.realtime import LiveSession
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY
from finance_mcp.plugins.finance.steps import collection

from ..scheduling import tick
from .samples import CODE, DAY


@pytest.mark.parametrize(("market", "prefix"), [("a_stock", "rt"), ("a_etf", "rt_etf")])
def test_live_archive_isolates_minutes_repairs_and_queries(tmp_path, market, prefix):
    store = Market(tmp_path)
    root = tmp_path / market / "realtime" / DAY
    paths = {
        f"{prefix}_min_0930": root / f"{prefix}_min/0930.json",
        f"{prefix}_min_0945": root / f"{prefix}_min/0945.json",
        f"{prefix}_min_daily_0945": root / f"{prefix}_min_daily/0945.json",
        f"{prefix}_k": tmp_path / "queries" / f"{prefix}_k" / f"{DAY}.json",
        f"{prefix}_min": tmp_path / "queries" / f"{prefix}_min" / f"{DAY}.json",
    }
    for name in paths:
        store.publish(name, DAY, pd.DataFrame({"origin": [name]}))
    pinned = store.snapshot(list(paths))
    for name, path in paths.items():
        assert store.metadata(name, DAY) == path
        assert pinned.path(name, DAY) == path.with_suffix(f".{pinned.partitions[name][DAY]}.parquet")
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
        "finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime",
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
    monkeypatch.setattr("finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime", clock)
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
    assert list(store.root.glob(f"*/realtime/{DAY}/*/*.json")) == [store.metadata(window, DAY)]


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
    from finance_mcp.plugins.finance.data.tushare.collection.realtime import valid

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
