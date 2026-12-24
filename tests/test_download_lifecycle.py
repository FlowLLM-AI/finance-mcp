"""Exercise the boundary between a scheduled Job and partition publication."""

import asyncio
import threading
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import FinanceMcpApp
from finance_mcp.components.tushare.collection import batches
from finance_mcp.components.tushare.quality.minutes import grid
from finance_mcp.components.tushare.store import partition
from finance_mcp.utils.dates import SHANGHAI
from finance_mcp.utils.files import atomic

from .scheduling import tick


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as service:
        yield service


@pytest.mark.parametrize(("hour", "fail"), [(17, False), (22, False), (22, True)])
async def test_hk_job_preserves_completed_partitions(app, hour, fail):
    client = await app.graph.get("tushare", "default")
    now = datetime(2026, 12, 17, hour)
    days = [(now - timedelta(days=i)).strftime("%Y%m%d") for i in range(7)]
    client.store.publish("hk_tradecal", "static", pd.DataFrame({"cal_date": days, "is_open": 1}))
    client.store.publish("hk_basic", "static", pd.DataFrame({"ts_code": ["00001.HK"]}))
    fetched = []

    async def fetch(name, query, **kwargs):
        fetched.append(name)
        if name == "hk_fina_indicator":
            return pd.DataFrame(
                [
                    {
                        "ts_code": "00001.HK",
                        "end_date": "20261101",
                        "report_type": "A",
                        "std_report_date": "20261101",
                    }
                ]
            )
        if fail and name == "hk_daily":
            raise ValueError("Unavailable")
        field = "cum_adjfactor" if name == "hk_adjfactor" else "close"
        return pd.DataFrame([{"ts_code": "00001.HK", "trade_date": query["trade_date"], field: 3.0}])

    client.fetch = fetch
    result = await tick(app.job_manager, "tushare_hk_daily_cron", due=now.isoformat() + "+08:00")
    if fail:
        assert not result.success
        assert len(result.metadata["completed"]) == 14
        assert len(result.metadata["failures"]) == 7
        assert "hk_fina_indicator" not in fetched
    else:
        assert result.success
        assert len(fetched) == (22 if hour == 22 else 21)
        assert [row["dataset"] for row in result.answer] == fetched


@pytest.mark.parametrize("fail", [False, True])
async def test_cancel_during_commit_keeps_partition_claim(app, monkeypatch, fail):
    client = await app.graph.get("tushare", "default")
    store = client.store
    claim = ("stk_limit", "20241202")
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [claim[1]], "is_open": [1]}))
    row = {"ts_code": "600000.SH", "trade_date": claim[1], "down_limit": 9.0, "up_limit": 11.0}
    client.fetch = AsyncMock(return_value=pd.DataFrame([row]))
    entered, release = threading.Event(), threading.Event()
    publish = store.publish

    def blocked(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        if fail:
            raise ValueError("Publication failed")
        return publish(*args, **kwargs)

    monkeypatch.setattr(store, "publish", blocked)
    task = asyncio.create_task(app.call("tushare_download", datasets=[claim[0]], day=claim[1]))
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        await asyncio.wait([task], timeout=0.1)
        with pytest.raises(ValueError, match="already"), store.claim(*claim):
            pytest.fail("A writer entered while a cancelled download was still publishing")
    finally:
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    with store.claim(*claim):
        if fail:
            assert store.info(*claim) is None
        else:
            assert store.info(*claim)["rows"] == 1
    monkeypatch.setattr(store, "publish", publish)
    retry = await app.call("tushare_download", datasets=[claim[0]], day=claim[1])
    assert retry.success
    assert retry.answer[0]["changed"] is fail


async def test_snapshot_respects_in_flight_claim_and_deduplicates(app, monkeypatch):
    now = datetime(2026, 12, 17, 10, tzinfo=SHANGHAI)
    monkeypatch.setattr("finance_mcp.steps.shared.collection.clock", lambda ctx: now)
    client = await app.graph.get("tushare", "default")
    day = now.strftime("%Y%m%d")
    params = {"ts_code": "600000.SH"}
    key = partition("rt_k", day, params)
    provider = AsyncMock(return_value=pd.DataFrame([params]))
    monkeypatch.setattr(client, "fetch", provider)
    with client.store.claim("rt_k", key):
        blocked = await app.call("tushare_realtime", datasets=["rt_k"], params=params)
        assert not blocked.success
        provider.assert_not_awaited()
    retry = await app.call("tushare_realtime", datasets=["rt_k", "rt_k"], params=params)
    assert retry.success
    assert len(retry.answer) == 1
    provider.assert_awaited_once()


@pytest.mark.parametrize("damage", ["truncated", "schema"])
def test_damaged_minute_checkpoint_is_a_cache_miss(tmp_path, damage):
    path = tmp_path / "partial.parquet"
    if damage == "truncated":
        path.write_bytes(b"PAR1")
    else:
        pd.DataFrame({"ts_code": ["600000.SH"]}).to_parquet(path)
    assert batches.read_batch(path, "20240102", "1min", ["600000.SH"]) is None


async def test_missing_roster_keeps_prior_hk_step_results(app, monkeypatch):
    client = await app.graph.get("tushare", "default")
    now = datetime(2026, 12, 17, 22, tzinfo=SHANGHAI)
    days = [(now - timedelta(days=i)).strftime("%Y%m%d") for i in range(7)]
    client.store.publish("hk_tradecal", "static", pd.DataFrame({"cal_date": days, "is_open": 1}))

    async def fetch(name, params, **kwargs):
        field = "cum_adjfactor" if name == "hk_adjfactor" else "close"
        return pd.DataFrame([{"ts_code": "00001.HK", "trade_date": params["trade_date"], field: 1.0}])

    monkeypatch.setattr(client, "fetch", fetch)
    result = await tick(app.job_manager, "tushare_hk_daily_cron", due=now.isoformat())
    assert not result.success
    assert result.metadata["error"]["code"] == "collection_failed"
    assert len(result.metadata["completed"]) == 21
    assert "hk_basic" in result.metadata["failures"][0]["error"]


async def test_history_deduplicates_and_checks_day_before_fetch(app, monkeypatch):
    client = await app.graph.get("tushare", "default")
    row = {"ts_code": "600000.SH", "trade_date": "20241202"}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "fetch", provider)
    bad = await app.call("tushare_download", datasets=["stk_limit"], day="20240230")
    assert bad.metadata["error"]["code"] == "invalid_request"
    provider.assert_not_awaited()
    result = await app.call("tushare_download", datasets=["stk_limit", "stk_limit"], day=row["trade_date"])
    assert result.success
    assert len(result.answer) == 1
    provider.assert_awaited_once()


async def test_missing_data_with_null_revision_never_passes_coverage(app):
    client = await app.graph.get("tushare", "default")
    state = client.store.state("daily", "20240102")
    atomic(state / "info.json", {"revision": None, "rows": 1})
    result = await app.call("tushare_coverage", dataset="daily", partition="20240102")
    assert result.success
    assert not result.answer["complete"]


@pytest.mark.parametrize("columns", [["unknown"], ["close", "close"], ["*"]])
async def test_unknown_or_ambiguous_columns_are_invalid_requests(app, columns):
    client = await app.graph.get("tushare", "default")
    client.store.publish("daily", "20240102", pd.DataFrame({"close": [10], "vol": [20]}))
    result = await app.call("tushare_read", dataset="daily", partition="20240102", columns=columns)
    assert not result.success
    assert result.metadata["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("source", ["daily", "etf_basic"])
async def test_minute_publish_requires_unchanged_universe(app, monkeypatch, source):
    client = await app.graph.get("tushare", "default")
    store = client.store
    day = "20240103"
    fund = source == "etf_basic"
    code = "510300.SH" if fund else "600000.SH"
    dataset = "etf_mins_1min" if fund else "stk_mins_1min"
    roster = pd.DataFrame({"ts_code": [code]})
    store.publish("fund_daily" if fund else "daily", day, roster)
    if fund:
        store.publish(source, "static", roster)

    async def fetch(*args, **kwargs):
        store.publish(source, "static" if fund else day, roster.assign(revised=True))
        return pd.DataFrame(
            {
                "trade_time": sorted(grid(day, "1min")),
                "ts_code": code,
                "open": 1,
                "high": 1,
                "low": 1,
                "close": 1,
                "vol": 1,
                "amount": 1,
            }
        )

    monkeypatch.setattr(client, "query", fetch)
    result = await app.call("tushare_download", datasets=[dataset], day=day)
    assert not result.success
    assert f"Changed {source} reference" in result.metadata["failures"][0]["error"]
    assert store.info(dataset, day) is None
    assert (await app.call("tushare_download", datasets=[dataset], day=day)).success
