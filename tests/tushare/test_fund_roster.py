"""Roster growth can reveal missing history long after the two-session refresh."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pandas as pd
import pytest
from reme_app import FlowError

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, read
from finance_mcp.plugins.finance.data.tushare.audit.checks import history_backfill
from finance_mcp.plugins.finance.data.tushare.audit.reports import save_fund_gaps
from finance_mcp.plugins.finance.data.tushare.collection import schedule, unpublished
from finance_mcp.plugins.finance.data.tushare.collection.history import History
from finance_mcp.plugins.finance.data.tushare.collection.roster import overdue, queue_fund_gaps
from finance_mcp.plugins.finance.data.tushare.collection.schedule import plan
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid
from finance_mcp.plugins.finance.data.tushare.quality.partition import complete
from finance_mcp.plugins.finance.steps.tushare.download import ScheduledTushareDownloadStep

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
    assert len(planned) == 4
    assert set(overdue(store, JOBS, "20261228")) == {(n, DAY) for n in JOBS}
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
    assert (read(marker) or {})["missing_only"] == ["15min"]
    client.query = AsyncMock(return_value=bars(DAY, "15min", NEW))
    results = await history.collect_day("etf_mins", DAY, {})
    assert len(results) == 1
    assert results[0]["dataset"] == "etf_mins_15min"
    assert results[0]["changed"]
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
    store.metadata("etf_mins_5min", DAY).unlink()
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


async def test_verified_symbols_publish_once_and_retry_keeps_the_gap_visible(store):
    failed = "510500.SH"
    codes = [OLD, NEW, failed]
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": codes}))
    store.publish("fund_daily", DAY, pd.DataFrame({"ts_code": codes, "trade_date": DAY, "vol": 241.0}))
    queue_fund_gaps(store, DAY)
    name = "etf_mins_1min"
    marker = store.checked(".pending", DAY, name)
    prior = store.info(name, DAY)
    good = bars(DAY, "1min", NEW)
    bad = bars(DAY, "1min", failed).assign(vol=0)
    query = AsyncMock(side_effect=[pd.concat([good, bad]), bad, bars(DAY, "1min", failed)])
    history = History(Mock(query=query), store, NOW, "close", True)
    (partial,) = await history.collect_day(name, DAY, {}, pending_only=True)
    assert partial["missing"] == [failed]
    assert partial["expected"] == 3
    assert partial["repair"]["codes"] == [NEW]
    assert partial["repair"]["previous_revision"] == prior["revision"]
    assert not complete(store.info(name, DAY))
    assert set(pd.read_parquet(store.file(name, DAY)).ts_code) == {OLD, NEW}
    assert (read(marker) or {})["missing_only"] == ["1min"]
    assert history_backfill(store, NOW)["partial"] == 1
    (fixed,) = await history.collect_day(name, DAY, {}, pending_only=True)
    assert complete(fixed)
    assert fixed["repair"]["codes"] == [failed]
    assert fixed["repair"]["previous_revision"] == partial["revision"]
    assert history_backfill(store, NOW)["completed"] == 1
    assert [c.args[1]["ts_code"] for c in query.await_args_list] == [f"{NEW},{failed}", failed, failed]
    assert not marker.exists()
    assert set(pd.read_parquet(store.file(name, DAY)).ts_code) == set(codes)


def test_cold_rechecks_rotate_once_per_day_with_a_minimum_interval(store):
    sessions = ["20081231", "20090105", "20100104", "20100105", "20100106"]
    for day in sessions:
        store.publish("fund_daily", day, pd.DataFrame({"ts_code": [OLD], "vol": 241, "trade_date": day}))
    for freq in ("1min", "5min", "15min"):
        anchor = "20100107" if freq == "1min" else "20090106"
        store.publish(f"etf_mins_{freq}", anchor, bars(anchor, freq, OLD))
    marker = store.checked(".pending", "20100105", "etf_mins")
    atomic(marker, {"missing_only": ["15min"]})
    orphan = store.version_path("etf_mins_1min", "20100106", "0" * 64)
    atomic(orphan, b"orphan")
    first = unpublished.reserve(store, NOW, DAY)
    assert len(first) == 6
    assert ("etf_mins_1min", "20100104") in first
    assert not unpublished.reserve(store, NOW, DAY)
    second = unpublished.reserve(store, NOW + timedelta(days=1), DAY)
    assert len(second) == 2
    assert not set(first).intersection(second)
    assert not unpublished.reserve(store, NOW + timedelta(days=6), DAY)
    assert unpublished.reserve(store, NOW + timedelta(days=7), DAY) == first
    assert not any(d == "20081231" or (d == "20090105" and n.endswith("_1min")) for n, d in first + second)
    assert ("etf_mins_1min", "20100106") not in first + second
    assert ("etf_mins_5min", "20100105") not in first + second


async def test_unpublished_requires_all_symbols_and_never_overwrites_a_concurrent_writer(store):
    name = "etf_mins_15min"
    day = "20261228"
    store.publish("fund_daily", day, pd.DataFrame({"ts_code": [OLD, NEW], "vol": 241, "trade_date": day}))
    original = bars(day, "15min", OLD)
    addition = bars(day, "15min", NEW)
    query = AsyncMock(side_effect=[original, addition.assign(vol=0)])
    history = History(Mock(query=query), store, NOW, "close", True)
    result = await history.collect_unpublished(name, day)
    assert result
    assert "volume mismatch" in result["error"]
    assert not store.info(name, day)
    assert not store.checked(".pending", day).exists()

    async def concurrent(*args, **kwargs):
        store.publish(name, day, original)
        return pd.concat([original, addition])

    query.side_effect = concurrent
    result = await history.collect_unpublished(name, day)
    assert result
    assert "already exists" in result["error"]
    assert await history.collect_unpublished(name, day) is None
    pd.testing.assert_frame_equal(pd.read_parquet(store.file(name, day)), original)
    assert history_backfill(store, NOW)["failed"] == 1


async def test_close_recovers_one_missing_frequency_and_observes_quota_guard(store, monkeypatch):
    day = "20261222"
    days = [day, DAY, "20261228", "20261229"]
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": days, "is_open": 1}))
    for session in (day, "20261228", "20261229"):
        store.publish(
            "fund_daily", session, pd.DataFrame({"ts_code": [OLD], "vol": 241, "trade_date": session})
        )
    for freq in ("1min", "5min"):
        store.publish(f"etf_mins_{freq}", day, bars(day, freq, OLD))
    wait = AsyncMock()
    guard = AsyncMock()
    monkeypatch.setattr(unpublished, "asyncio", Mock(sleep=wait))
    monkeypatch.setattr(schedule, "guard", guard)

    async def fetch(endpoint, params, *args, **kwargs):
        session = params["start_date"][:10].replace("-", "")
        if session == day:
            await kwargs["guard"](endpoint, params)
        return bars(session, params["freq"], params["ts_code"])

    history = History(Mock(query=fetch), store, NOW, "close", True)
    results = await history.collect(JOBS, day=None, days=2, params={})
    cold = [row for row in results if row.get("backfill") == "unpublished"]
    assert len(cold) == 1
    assert cold[0]["dataset"] == "etf_mins_15min"
    assert cold[0]["changed"]
    assert store.info("etf_mins_15min", day)["rows"] == 17
    guard.assert_awaited_once()
    wait.assert_awaited_once_with(1)


def test_only_historical_failures_are_separate_from_daily_status():
    ctx = Mock(values={}, metadata={})
    failed = {"dataset": JOBS[0], "day": DAY, "error": "empty"}
    old = {**failed, "backfill": "retry"}
    step = ScheduledTushareDownloadStep()
    assert step.finish(ctx, [old]) == [old]
    assert ctx.metadata["history_backfill"]["issues"] == [old]
    with pytest.raises(FlowError, match="partitions failed"):
        step.finish(ctx, [failed])
    assert ctx.metadata["failures"] == [failed]


def test_fund_history_uses_unique_codes_across_listing_states(store, tmp_path):
    from finance_mcp.plugins.finance.data.tushare.quality.minutes import minute_requirements

    directory = pd.DataFrame(
        {
            "ts_code": [OLD, NEW, NEW],
            "list_status": ["D", "P", "L"],
            "list_date": ["20170101", None, "20270101"],
        }
    )
    info = store.publish("etf_basic", "static", directory, status="conflicted")
    refs = {}
    codes, _, _ = minute_requirements(store, "a_etf", DAY, "1min", {}, references=refs)
    assert set(codes) == {OLD, NEW}
    assert refs["etf_basic", "static"] == info["revision"]
    report = save_fund_gaps(store, tmp_path / "audit")
    assert report["missing_by_frequency"] == {f"etf_mins_{step}min": 1 for step in (1, 5, 15)}
    assert set(queue_fund_gaps(store, DAY)) == {(name, DAY) for name in JOBS}
    assert read(store.state("etf_basic", "static") / "minute-roster.json") == sorted([OLD, NEW])
    store.publish("fund_daily", DAY, pd.DataFrame({"ts_code": [OLD, NEW]}), status="conflicted")
    with pytest.raises(ValueError, match="Conflicting records"):
        minute_requirements(store, "a_etf", DAY, "1min", {})


def test_bad_etf_keys_stop_a_history_checkpoint(store):
    prior = store.state("etf_basic", "static") / "minute-roster.json"
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [OLD, None]}))
    with pytest.raises(ValueError, match="ETF directory"):
        queue_fund_gaps(store, DAY)
    assert read(prior) == [OLD]


async def test_duplicate_repair_failure_backs_off_without_losing_its_target(store):
    queue_fund_gaps(store, "20261229")
    client = Mock(query=AsyncMock(return_value=pd.DataFrame()))
    marker = store.checked(".pending", DAY, "etf_mins_1min")

    async def retry(days):
        return await History(client, store, NOW + timedelta(days=days), "close", True).collect_day(
            "etf_mins_1min", DAY, {}, pending_only=True
        )

    assert (await retry(0))[0]["error"]
    assert (read(marker) or {})["retry_after"] == "20261230"
    assert (await retry(1))[0]["error"]
    assert (read(marker) or {})["retry_after"] == "20270101"
    client.query.reset_mock()
    assert not await retry(2)
    client.query.assert_not_awaited()
    client.query.return_value = bars(DAY, "1min", NEW)
    assert (await retry(3))[0]["changed"]
    assert not marker.exists()


async def test_bounded_stock_sample_cannot_publish_a_partial_session(store):
    day = "20261222"
    name = "stk_mins_5min"
    code = "600000.SH"
    quotes = pd.DataFrame({"ts_code": [code, "600001.SH"], "vol": [242, 241], "trade_date": day})
    store.publish("daily", day, quotes)
    store.publish(name, DAY, bars(DAY, "5min", code))
    client = Mock(query=AsyncMock(return_value=bars(day, "5min", code)))
    history = History(client, store, NOW, "close", True)
    results = await history.backfill(["stk_mins_1min", "stk_mins"], DAY)
    (sample,) = results
    assert sample["status"] == "sampled"
    assert sample["absent"] == ["600001.SH"]
    assert sample["volume_deltas"] == {code: -100.0}
    assert not store.info(name, day)
    assert not store.has_files(name, day)
    assert not await history.backfill(["stk_mins_1min", "stk_mins"], DAY)
    client.query.assert_awaited_once()
    summary = history_backfill(store, NOW)
    assert summary["completed"] == 0
    assert summary["stock_samples"][0]["sampled"] == 2
