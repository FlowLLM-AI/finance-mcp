"""End-to-end market jobs with deterministic exchange and commodity responses."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from flowllm.core import Caller

from finance_mcp import FinanceMcpApp
from finance_mcp.components.market import binance, commodities, store
from finance_mcp.components.market.coverage import coverage
from finance_mcp.components.market.store import Series
from finance_mcp.steps.shared import collection
from finance_mcp.utils.dates import SHANGHAI
from finance_mcp.utils.http import ProviderError

NOW = datetime(2025, 1, 3, 8, 10, tzinfo=SHANGHAI)
PAIR = {"dataset": "binance_daily", "symbol": "BTCUSDT"}
MINUTES = {**PAIR, "dataset": "binance_1min"}
PERIOD = {"start": "2024-12-27", "end": "2025-01-03"}


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.setattr(collection, "clock", lambda ctx: NOW)
    monkeypatch.delenv("GOLD_API_KEY", raising=False)
    monkeypatch.delenv("FINANCE_METALS_ENABLED", raising=False)
    async with FinanceMcpApp(workspace_dir=str(tmp_path)) as application:
        yield application


async def candles(method, url, *, params):
    daily = params["interval"] == "1d"
    size = 86_400_000 if daily else 60_000
    n = size // 60_000
    if daily:
        assert params["timeZone"] == "8"
        assert datetime.fromtimestamp(params["startTime"] / 1000, UTC).hour == 16
    assert params["endTime"] + 1 == params["startTime"] + size * params["limit"]
    return [
        [t, "1", "2", "1", "2", str(3 * n), t + size - 1, str(6 * n), 4 * n, "1", "2", "0"]
        for t in range(params["startTime"], params["endTime"], size)
    ]


async def test_daily_cross_year_revisions_and_closed_boundary(app, monkeypatch, tmp_path):
    fetch = AsyncMock(side_effect=candles)
    monkeypatch.setattr(binance, "request", fetch)
    result = await app.call("market_download", datasets=["binance_daily"])
    assert result.answer[0]["inserted"] == 7
    assert set(result.answer[0]["versions"]) == {"2024", "2025"}
    again = await app.call("market_download", datasets=["binance_daily"], **PERIOD)
    assert again.answer[0]["unchanged"] == 7
    assert not list(tmp_path.rglob("revisions"))
    page = await app.call("market_read", **PAIR, **PERIOD, columns=["open_time"], offset=5, limit=1)
    assert page.answer["rows"] == [{"open_time": "2025-01-01T00:00:00+08:00"}]
    assert (await app.call("market_coverage", **PAIR, **PERIOD)).answer["complete"]
    future = await app.call(
        "market_download", datasets=["binance_daily"], start="2025-01-03", end="2025-01-04"
    )
    assert future.answer[0]["status"] == "not_closed"
    assert fetch.await_count == 2

    async def edited(*args, **kwargs):
        rows = await candles(*args, **kwargs)
        rows[-1][8] += 1
        return rows

    fetch.side_effect = edited
    revision = await app.call("market_download", datasets=["binance_daily"], days=1)
    assert revision.answer[0]["updated"] == 1
    assert len(list(tmp_path.rglob("revisions/*.parquet"))) == 1
    latest = (await app.call("market_read", **PAIR)).answer["rows"]
    assert len(latest) == 1
    assert latest[0]["trade_count"] == 5761


async def test_live_candle_does_not_publish_history(app, monkeypatch, tmp_path):
    quote = AsyncMock(
        return_value={"symbol": "BTCUSDT", "closed": False, "open_time": NOW, "close": Decimal("123.4")}
    )
    monkeypatch.setattr(binance, "current_day", quote)
    result = await app.call("market_realtime", dataset="binance_daily")
    assert result.answer[0]["closed"] is False
    assert not list(tmp_path.rglob("*.parquet"))
    assert (await app.call("market_read", **PAIR)).answer["rows"] == []


async def test_interrupted_market_publication_recovers_only_the_matching_file(app, tmp_path, monkeypatch):
    monkeypatch.setattr(binance, "request", candles)
    args = {"datasets": ["binance_daily"], "days": 1}
    series = Series(tmp_path / "resource/market", "binance_daily", "BTCUSDT")
    path, info = series.paths("2025")
    original = store.atomic

    def interrupt(target, data):
        if target == info:
            raise OSError("interrupted after writing parquet")
        original(target, data)

    monkeypatch.setattr(store, "atomic", interrupt)
    failed = await app.call("market_download", **args)
    assert failed.metadata["error"]["code"] == "storage_error"
    assert not info.exists()
    assert (await app.call("market_coverage", **PAIR)).answer["complete"]
    assert len((await app.call("market_read", **PAIR)).answer["rows"]) == 1
    assert not info.exists()
    monkeypatch.setattr(store, "atomic", original)
    retry = await app.call("market_download", **args)
    assert retry.answer[0]["unchanged"] == 1
    assert info.exists()
    assert not info.with_name("next.json").exists()
    assert not series.windows()
    path.unlink()
    series.folder.rmdir()
    report = await app.call("market_coverage", **PAIR, days=1)
    assert report.answer["days"][0]["status"] == "damaged"


async def test_unknown_column_is_rejected_even_without_rows(app):
    result = await app.call("market_read", **PAIR, columns=["bad_column"])
    assert result.metadata["error"]["code"] == "invalid_request"


async def test_startup_before_check_time_uses_last_due_day(tmp_path, monkeypatch):
    job = "market_check_cron"
    monkeypatch.setattr(collection, "clock", lambda ctx: NOW.replace(hour=6))
    monkeypatch.setattr(binance, "request", candles)
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs[job], "init")
        assert result.answer[0]["start"] == "2025-01-01T00:00:00+00:00"
        monkeypatch.setattr(collection, "clock", lambda ctx: NOW)
        result = await manager.scheduled(manager.jobs[job], "scheduled", NOW.isoformat())
        assert result.answer[0]["start"] == "2025-01-02T00:00:00+00:00"


async def test_validation_and_grants_precede_all_downloads(app, monkeypatch, tmp_path):
    request = AsyncMock()
    monkeypatch.setattr(binance, "request", request)
    job = "market_download"
    caller = Caller("reader", {job: {"targets": ["binance_daily:BTCUSDT"]}})
    denied = await app.job_manager.call(
        job, {"datasets": ["binance_daily"], "symbols": ["BTCUSDT", "ETHUSDT"]}, caller
    )
    assert not denied.success
    for options in (
        {"datasets": ["binance_daily"], "symbols": ["../BTC"]},
        {"datasets": ["binance_daily", "wti_daily"], "symbols": ["BTCUSDT"]},
        {"datasets": ["metals_daily"]},
        {"datasets": ["metals_spot"]},
    ):
        assert not (await app.call(job, **options)).success
    request.assert_not_awaited()
    assert not (tmp_path / "resource").exists()


async def test_check_replaces_bad_utc_file_and_compares_two_partitions(tmp_path, monkeypatch):
    job = "market_check_cron"
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        monkeypatch.setattr(binance, "request", candles)
        period = {"start": "2025-01-01", "end": "2025-01-03"}
        assert (
            await service.call("market_download", datasets=["binance_daily", "binance_1min"], **period)
        ).success
        file = next(tmp_path.rglob("20250102.parquet"))
        file.write_bytes(b"damaged")
        report = await service.call("market_coverage", **MINUTES, **period)
        assert report.answer["days"][1]["status"] == "damaged"
        assert not (await service.call("market_read", **MINUTES, **period)).success
        manager = service.job_manager
        checked = await manager.scheduled(manager.jobs[job], "scheduled", NOW.isoformat())
        assert checked.answer[-1]["daily_check"] == "match"
        assert (await service.call("market_coverage", **MINUTES, **period)).answer["complete"]
        assert (await manager.scheduled(manager.jobs[job], "scheduled", NOW.isoformat())).answer == []


async def test_collect_failed_symbol_and_repair_pending(app, monkeypatch, tmp_path):
    async def partial(*args, **kwargs):
        if kwargs["params"]["symbol"] == "ETHUSDT":
            raise ProviderError("provider_busy")
        return await candles(*args, **kwargs)

    monkeypatch.setattr(binance, "request", partial)
    args = {"datasets": ["binance_daily"], "symbols": ["BTCUSDT", "ETHUSDT"]}
    failed = await app.call("market_download", **args, days=3)
    assert failed.metadata["completed"][0]["inserted"] == 3
    assert failed.metadata["failures"][0]["symbol"] == "ETHUSDT"
    pending = tmp_path / "resource/market/.pending/binance_daily/ETHUSDT.json"
    assert pending.is_file()
    monkeypatch.setattr(binance, "request", candles)
    await app.call("market_download", **args, days=1)
    assert pending.is_file()
    await app.call("market_download", **args, days=3)
    assert not pending.exists()


async def test_wti_real_observation_date_and_empty_range(app, monkeypatch):
    fetch = AsyncMock(return_value=b"Date,Price\n2020-04-20,-36.98\n2020-04-21,8.91\n")
    monkeypatch.setattr(commodities, "request", fetch)
    assert (await app.call("market_download", datasets=["wti_daily"])).answer[0]["inserted"] == 2
    assert (await app.call("market_download", datasets=["wti_daily"], days=1)).answer[0][
        "status"
    ] == "no_observation"
    query = {"dataset": "wti_daily", "symbol": "WTI", "start": "2020-04-20", "end": "2020-04-22"}
    assert Decimal((await app.call("market_read", **query)).answer["rows"][0]["close"]) == Decimal("-36.98")
    assert (await app.call("market_coverage", **query)).answer["complete"] is None
    fetch.return_value = b"Date,Price\n2020-04-20,NaN"
    assert not (await app.call("market_download", datasets=["wti_daily"])).success


async def test_metal_schedule_defaults_and_opt_out(app, monkeypatch):
    catalog = (await app.call("market_catalog")).answer
    assert catalog["metals_spot"]["enabled"]
    assert not catalog["metals_daily"]["enabled"]
    monkeypatch.setenv("GOLD_API_KEY", "fixture")
    monkeypatch.setenv("FINANCE_METALS_ENABLED", "0")
    catalog = (await app.call("market_catalog")).answer
    assert not catalog["metals_spot"]["enabled"]
    assert not catalog["metals_daily"]["enabled"]
    manager = app.job_manager
    result = await manager.scheduled(manager.jobs["market_spot_cron"], "init")
    assert result.success
    assert result.answer == []


async def test_metals_quotes_and_hourly_budget(app, monkeypatch):
    monkeypatch.setenv("GOLD_API_KEY", "fixture")

    async def send(method, url, **kwargs):
        if "/price/" in url:
            return httpx.Response(200, json={"updatedAt": NOW.isoformat(), "price": 92.5, "symbol": "XAG"})
        return httpx.Response(200, json={**kwargs["params"], "open": 1, "high": 2, "low": 1, "close": 2})

    provider = AsyncMock(side_effect=send)
    monkeypatch.setattr(httpx.AsyncClient, "request", provider)
    catalog = (await app.call("market_catalog")).answer
    assert catalog["metals_daily"]["enabled"]
    for field in ("inserted", "unchanged"):
        result = await app.call("market_realtime", dataset="metals_spot", symbols=["XAG"])
        assert result.answer[0][field] == 1
    limited = await app.call("market_download", datasets=["metals_daily"], symbols=["XAU"], days=11)
    assert limited.metadata["failures"][0]["error"] == "gold_hourly_limit"
    assert provider.await_count == 12


async def test_concurrent_metals_share_rolling_budget_including_retries(app, monkeypatch):
    monkeypatch.setenv("GOLD_API_KEY", "fixture")
    now = NOW.timestamp()
    monkeypatch.setattr(store, "time", SimpleNamespace(time=lambda: now))
    calls = []

    async def send(method, url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={**kwargs["params"], "open": 1, "high": 2, "low": 1, "close": 2})

    monkeypatch.setattr(httpx.AsyncClient, "request", AsyncMock(side_effect=send))

    async def download(symbol, days):
        return await app.call("market_download", datasets=["metals_daily"], symbols=[symbol], days=days)

    results = await asyncio.gather(download("XAU", 5), download("XAG", 5))
    errors = [f["error"] for result in results for f in result.metadata.get("failures", [])]
    assert errors == ["gold_hourly_limit"]
    assert len(calls) == 10
    now += 3599
    assert not (await download("XAG", 1)).success
    assert len(calls) == 10
    now += 1
    assert (await download("XAG", 1)).success
    assert len(calls) == 11


async def test_daily_schedule_runs_only_due_datasets(tmp_path, monkeypatch):
    job = "market_daily_cron"
    monkeypatch.delenv("GOLD_API_KEY", raising=False)
    monkeypatch.setattr(binance, "request", candles)
    monkeypatch.setattr(commodities, "request", AsyncMock(return_value=b"Date,Price\n2025-01-01,70.21"))
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        manager = service.job_manager
        for hour, expected in [(0, ["binance_daily"]), (8, ["binance_daily", "wti_daily"])]:
            due = NOW.replace(hour=hour, minute=5).isoformat()
            result = await manager.scheduled(manager.jobs[job], "scheduled", due)
            assert [row["dataset"] for row in result.answer] == expected
            assert (await manager.scheduled(manager.jobs[job], "scheduled", due)).answer == []


async def test_check_repairs_exact_missing_minute(tmp_path, monkeypatch):
    job = "market_check_cron"
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs={job: {"enabled": True}}) as service:
        request = AsyncMock(side_effect=candles)
        monkeypatch.setattr(binance, "request", request)
        start = datetime(2025, 1, 2, tzinfo=UTC)
        stop = datetime(2025, 1, 3, tzinfo=UTC)
        rows = await binance.history("BTCUSDT", start, stop, daily=False)
        omitted = rows.pop(93)
        series = Series(tmp_path / "resource/market", "binance_1min", "BTCUSDT")
        series.publish(rows)
        report = coverage(series, start, stop)["days"][0]
        assert report["missing"] == [["2025-01-02T01:33:00+00:00", "2025-01-02T01:34:00+00:00"]]
        request.reset_mock()
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs[job], "scheduled", NOW.isoformat())
        assert result.answer[0]["inserted"] == 1
        request.assert_awaited_once()
        assert request.await_args is not None
        params = request.await_args.kwargs["params"]
        assert params["limit"] == 1
        assert params["startTime"] == int(omitted["open_time"].timestamp() * 1000)
        assert coverage(series, start, stop)["complete"]
