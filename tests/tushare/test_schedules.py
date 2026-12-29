"""Trigger the intended local trading sessions and enforce publication deadlines."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.data.tushare.collection import schedule
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY
from finance_mcp.plugins.finance.steps import collection

from ..scheduling import tick
from .samples import CODE, DAY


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
            "steps": [
                {
                    "backend": "scheduled_tushare_download_step",
                    "refs": {"tushare": "default"},
                    "settings": {"batch": {"datasets": ["stk_limit"], "day": DAY}},
                }
            ],
        }
    }
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, jobs=config) as service:
        client = await service.component("tushare")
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
