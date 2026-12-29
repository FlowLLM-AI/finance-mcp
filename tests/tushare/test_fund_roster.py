"""Roster growth can reveal missing history long after the two-session refresh."""

from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, read
from finance_mcp.plugins.finance.data.tushare.audit.reports import save_fund_gaps
from finance_mcp.plugins.finance.data.tushare.collection.history import History
from finance_mcp.plugins.finance.data.tushare.collection.roster import queue_fund_gaps
from finance_mcp.plugins.finance.data.tushare.collection.schedule import plan
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid

DAY = "20261223"
NOW = datetime(2026, 12, 29, 20, 30, tzinfo=SHANGHAI)
OLD = "510300.SH"
NEW = "160128.SZ"
JOBS = ["etf_mins_1min", "etf_mins"]


def bars(day, freq, code):
    stamps = sorted(grid(day, freq))
    size = int(freq[:-3])
    return pd.DataFrame(
        {
            "ts_code": code,
            "trade_time": stamps,
            "freq": freq,
            "open": 1,
            "close": 1,
            "high": 1,
            "low": 1,
            "vol": [100] + [100 * size] * (len(stamps) - 1),
            "amount": [100.0] + [100.0 * size] * (len(stamps) - 1),
        }
    )


@pytest.fixture
def store(tmp_path):
    s = Market(tmp_path / "quotes")
    s.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY, "20261228", "20261229"], "is_open": 1}))
    s.publish("fund_daily", DAY, pd.DataFrame({"ts_code": [OLD, NEW], "trade_date": DAY, "vol": 241.0}))
    s.publish("etf_basic", "static", pd.DataFrame({"ts_code": [OLD]}))
    for freq in ("1min", "5min", "15min"):
        s.publish(f"etf_mins_{freq}", DAY, bars(DAY, freq, OLD), started="2026-12-23T20:30:00+08:00")
    atomic(s.state("rt_etf_min", DAY) / "universe.json", [OLD])
    assert not queue_fund_gaps(s, DAY)
    s.publish("etf_basic", "static", pd.DataFrame({"ts_code": [OLD, NEW]}))
    return s


def test_full_scan_is_read_only_and_pending_retries_survive(store, tmp_path):
    report = save_fund_gaps(store, tmp_path / "reports")
    assert report["status"] == "incomplete"
    assert report["outside_live_roster"] == 1
    assert report["missing_by_frequency"] == {f"etf_mins_{step}min": 1 for step in (1, 5, 15)}
    assert not store.checked(".pending").exists()
    assert set(queue_fund_gaps(store, "20261229")) == {(n, DAY) for n in JOBS}
    assert queue_fund_gaps(store, "20261229") == []
    planned = list(plan(store, JOBS, NOW, window="close", day=None, count=2, params={}))
    assert {(n, d) for n, d, _ in planned[4:]} == {(n, DAY) for n in JOBS}
    with pytest.raises(ValueError, match="outside"):
        save_fund_gaps(store, store.root)


async def test_scheduled_scan_only_adds_absent_symbols_and_never_alters_live(store):
    for day in ("20261228", "20261229"):
        store.publish("fund_daily", day, pd.DataFrame({"ts_code": [OLD], "trade_date": day, "vol": 241.0}))
    prior = {freq: store.info(f"etf_mins_{freq}", DAY) for freq in ("1min", "5min", "15min")}
    calls = []

    async def fetch(api, params, *args, **kwargs):
        date = params["start_date"][:10].replace("-", "")
        if date == DAY:
            calls.append((params["ts_code"], params["freq"]))
        return bars(date, params["freq"], params["ts_code"])

    history = History(Mock(query=fetch), store, NOW, "close", True)
    result = await history.collect(JOBS, day=None, days=2, params={})
    assert not [x.get("error") for x in result if "error" in x]
    assert sorted(calls) == sorted((NEW, freq) for freq in prior)
    for freq, m in prior.items():
        dataset = f"etf_mins_{freq}"
        current = store.info(dataset, DAY)
        assert current["repair"]["previous_revision"] == m["revision"]
        assert current["repair"]["codes"] == [NEW]
        after = pd.read_parquet(store.file(dataset, DAY))
        pd.testing.assert_frame_equal(
            after.loc[after.ts_code == OLD].reset_index(drop=True), bars(DAY, freq, OLD)
        )
    assert read(store.state("rt_etf_min", DAY) / "universe.json") == [OLD]
    assert not store.checked(".pending", DAY).exists()
    more = save_fund_gaps(store, store.root.parent / "reports")
    assert not more["missing_by_frequency"]
    assert more["outside_live_roster"] == 1


async def test_retry_only_requests_failed_frequency_and_checks_daily_volume(store):
    queue_fund_gaps(store, "20261229")

    async def fetch(api, params, *args, **kwargs):
        frame = bars(DAY, params["freq"], NEW)
        return frame if params["freq"] == "5min" else frame.assign(vol=0)

    client = Mock(query=AsyncMock(side_effect=fetch))
    history = History(client, store, NOW, "close", True)
    before = store.info("etf_mins_15min", DAY)
    results = await history.collect_day("etf_mins", DAY, {})
    assert "error" not in results[0], results[0]
    assert "error" in results[1]
    assert store.info("etf_mins_15min", DAY) == before
    marker = store.checked(".pending", DAY, "etf_mins")
    assert (read(marker) or {})["missing_only"]
    client.query = AsyncMock(return_value=bars(DAY, "15min", NEW))
    results = await history.collect_day("etf_mins", DAY, {})
    assert results[0]["status"] == "unchanged"
    client.query.assert_awaited_once()
    assert not marker.exists()


async def test_changed_minute_file_is_not_overwritten_by_an_inflight_gap_fill(store):
    queue_fund_gaps(store, "20261229")
    name = "etf_mins_1min"

    async def fetch(*args, **kwargs):
        store.publish(name, DAY, bars(DAY, "1min", OLD).assign(updated=True))
        return bars(DAY, "1min", NEW)

    history = History(Mock(query=fetch), store, NOW, "close", True)
    (result,) = await history.collect_day(name, DAY, {})
    assert "Changed predecessor" in result["error"]
    assert pd.read_parquet(store.file(name, DAY)).updated.all()
    assert store.checked(".pending", DAY, name).exists()


def test_failed_scan_does_not_advance_roster_checkpoint(store, tmp_path):
    path = store.file("etf_mins_1min", DAY)
    original = path.read_bytes()
    path.write_bytes(b"broken")
    assert save_fund_gaps(store, tmp_path / "reports")["unverified"] == 1
    with pytest.raises(ValueError, match="Unverified"):
        queue_fund_gaps(store, "20261229")
    path.write_bytes(original)
    assert len(queue_fund_gaps(store, "20261229")) == 2


async def test_changed_schema_does_not_rewrite_existing_bars(store):
    queue_fund_gaps(store, "20261229")
    name = "etf_mins_1min"
    before = store.info(name, DAY)
    revised = bars(DAY, "1min", NEW).assign(vendor_field="new")
    query = AsyncMock(return_value=revised)
    history = History(Mock(query=query), store, NOW, "close", True)
    (result,) = await history.collect_day(name, DAY, {})
    assert "changed previously published rows" in result["error"]
    assert store.info(name, DAY) == before
    assert store.checked(".pending", DAY, name).exists()
    query.return_value = bars(DAY, "1min", NEW)
    (fixed,) = await history.collect_day(name, DAY, {})
    assert fixed["changed"]


async def test_retry_tracks_only_the_affected_partition_and_requires_its_predecessor(store):
    store.publish("etf_mins_15min", DAY, pd.concat([bars(DAY, "15min", c) for c in (OLD, NEW)]))
    queue_fund_gaps(store, "20261229")
    marker = store.checked(".pending", DAY, "etf_mins")
    assert (read(marker) or {})["missing_only"] == ["5min"]
    (store.state("etf_mins_5min", DAY) / "info.json").unlink()
    client = Mock(query=AsyncMock())
    history = History(client, store, NOW, "close", True)
    (failed,) = await history.collect_day("etf_mins", DAY, {})
    assert "Missing prior partition etf_mins_5min" in failed["error"]
    client.query.assert_not_awaited()
    assert (read(marker) or {})["missing_only"] == ["5min"]


async def test_consumed_roster_retry_never_becomes_a_full_refresh(store):
    queue_fund_gaps(store, "20261229")
    store.clear_pending(store.checked(".pending", DAY, "etf_mins"))
    client = Mock(query=AsyncMock())
    history = History(client, store, NOW, "close", True)
    assert await history.collect_day("etf_mins", DAY, {}, pending_only=True) == []
    client.query.assert_not_awaited()
