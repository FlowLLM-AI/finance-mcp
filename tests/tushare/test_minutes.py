"""Verify trading grids, retry checkpoints and minute repair coverage."""

import threading
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic
from finance_mcp.plugins.finance.data.tushare.collection import batches, publication, schedule
from finance_mcp.plugins.finance.data.tushare.collection.realtime import LiveSession
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid, minute_gaps
from finance_mcp.plugins.finance.steps import collection

from ..scheduling import tick
from .samples import CODE, DAY, daily_quote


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
        frame = pd.DataFrame({"trade_time": sorted(grid(day, freq)), "freq": freq, **daily_quote(code, day)})
        frame["vol"] = 0
        frame.loc[1, "vol"] = 12300
        return frame

    current_rows = bars(current)
    original = store.publish(dataset, day, current_rows, expected=1, missing=[])
    assert not (await coverage())["complete"]
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [current]}))
    store.publish("fund_daily", day, pd.DataFrame([daily_quote(current, day)]))
    assert (await coverage())["complete"]
    store.publish("fund_daily", day, pd.DataFrame([daily_quote(c, day) for c in (current, old)]))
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


async def test_cold_start_repairs_missing_including_halted(app, client, monkeypatch):
    store = client.store
    halted = "600001.SH"
    store.publish(
        "suspend_d", DAY, pd.DataFrame({"ts_code": [halted], "suspend_type": ["S"], "suspend_timing": [None]})
    )
    session = LiveSession(client, client.store, "a_stock", DAY)
    now = datetime(2024, 1, 3, 9, 33, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr(
        "finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime",
        SimpleNamespace(now=lambda tz: now),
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

    from finance_mcp.plugins.finance.data.tushare.collection.realtime import valid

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
    monkeypatch.setattr("finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime", clock)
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
        "finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime",
        SimpleNamespace(now=lambda tz: now),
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
    from finance_mcp.plugins.finance.data.tushare.quality.minutes import SLOTS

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


async def test_final_gap_fails_job_and_can_recover(app, client, monkeypatch):
    from finance_mcp.plugins.finance.data.tushare.quality.minutes import SLOTS

    store = client.store
    now = datetime(2024, 1, 3, 15, 5, 1, tzinfo=SHANGHAI)
    clock = SimpleNamespace(now=lambda tz: now)
    monkeypatch.setattr(collection, "clock", lambda ctx: now)
    monkeypatch.setattr("finance_mcp.plugins.finance.data.tushare.collection.realtime.datetime", clock)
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
