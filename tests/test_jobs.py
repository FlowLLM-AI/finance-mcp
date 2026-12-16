"""Exercise the real jobs against synthetic provider responses and local files."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from flowllm.core import Caller
from flowllm.services import Access

from finance_mcp import FinanceMcpApp
from finance_mcp.steps.connector.binance import klines
from finance_mcp.steps.connector.news import cls


@pytest.fixture
async def app(tmp_path):
    async with FinanceMcpApp(workspace_dir=str(tmp_path)) as application:
        yield application


@pytest.mark.parametrize("protocol", ["http", "mcp"])
async def test_loopback_publishes_data_jobs_without_credentials(app, monkeypatch, protocol):
    monkeypatch.delenv("FLOWLLM_TOKEN", raising=False)
    caller = Access(app).authenticate({}, protocol)
    jobs = app.job_manager.public(caller)
    assert {"cls_news_read", "cls_news_download", "binance_klines_download"} <= jobs.keys()
    assert not {"cls_news_cron", "binance_klines_cron", "manage_service", "manage_task"} & jobs.keys()
    read = await app.job_manager.call("cls_news_read", {"limit": 5}, caller)
    assert read.success
    assert read.answer == {"items": []}
    guide = await app.job_manager.call("build_skill", {"language": "zh"}, caller)
    assert guide.success
    assert "finance-mcp cls_news_read" in guide.answer


async def test_news_revisions_keep_reader_positions(app, tmp_path, monkeypatch):
    # Two different stories at the same Shanghai midnight, with one repeated ID.
    stamp = int(datetime(2025, 1, 1, 16, tzinfo=UTC).timestamp())
    first = {"id": 1, "ctime": stamp, "content": "original"}
    second = {**first, "id": 2, "content": "second"}
    page = {"errno": 0, "data": {"roll_data": [second, first, first]}}
    monkeypatch.setattr(cls, "request", AsyncMock(return_value=page))

    async def download():
        return await app.call("cls_news_download", start="2025-01-02", end="2025-01-03")

    one, two = await asyncio.gather(download(), download())
    assert sorted([one.answer["inserted"], two.answer["inserted"]]) == [0, 2]
    assert (tmp_path / "resource/cls_news/20250102.jsonl").is_file()

    async def read(**options):
        result = await app.call("cls_news_read", **options)
        assert result.success
        return [item["content"] for item in result.answer["items"]]

    assert await read(limit=1) == ["second"]
    assert await read(consumer="desk", limit=1) == ["original"]
    first.update(content="edited", modified_time=stamp + 1)
    update = await app.call("cls_news_download")
    assert update.answer == {"inserted": 0, "updated": 1, "unchanged": 1}
    assert await read(consumer="desk") == ["second"]
    assert await read(consumer="other") == ["edited", "second"]


async def test_news_keeps_latest_revision_within_one_download(app, monkeypatch):
    stamp = int(datetime(2025, 1, 1, 16, tzinfo=UTC).timestamp())
    old = {"id": 1, "ctime": stamp, "content": "draft"}
    new = {**old, "modified_time": stamp + 60, "content": "corrected"}
    page = {"errno": 0, "data": {"roll_data": [old, new, old]}}
    monkeypatch.setattr(cls, "request", AsyncMock(return_value=page))
    result = await app.call("cls_news_download", start="2025-01-02", end="2025-01-03")
    assert result.answer == {"inserted": 1, "updated": 0, "unchanged": 0}
    read = await app.call("cls_news_read")
    assert [item["content"] for item in read.answer["items"]] == ["corrected"]


async def test_candles_merge_by_utc_minute_across_pages_and_days(app, tmp_path, monkeypatch):
    trades = {}

    async def candles(method, url, *, params):
        return [
            [t, "1", "2", "1", "2", "3", t + 59_999, "6", trades.get(t, 4), "1", "2", "0"]
            for t in range(params["startTime"], params["endTime"], 60_000)
        ]

    monkeypatch.setattr(klines, "request", candles)
    job = "binance_klines_download"
    period = {"start": "2025-01-01", "end": "2025-01-03"}
    result = await app.call(job, **period)
    assert result.success
    assert result.answer["files"] == ["2025/01/01.parquet", "2025/01/02.parquet"]
    root = tmp_path / "resource/binance_klines/BTCUSDT"
    for day, file in enumerate(result.answer["files"], 1):
        bars = pd.read_parquet(root / file)
        expected = pd.date_range(datetime(2025, 1, day, tzinfo=UTC), periods=1440, freq="min")
        assert list(bars.open_time) == list(expected)
    repeat = await app.call(job, **period)
    assert repeat.answer["rows"] == 2880
    assert repeat.answer["files"] == []
    trades[int(datetime(2025, 1, 2, tzinfo=UTC).timestamp() * 1000)] = 5
    revised = await app.call(job, **period)
    assert revised.answer["files"] == ["2025/01/02.parquet"]
    bars = pd.read_parquet(root / "2025/01/02.parquet")
    assert len(bars) == 1440
    assert bars.trade_count.iloc[0] == 5


@pytest.mark.parametrize("job", ["cls_news_download", "binance_klines_download"])
async def test_reject_invalid_ranges_and_denied_targets_before_io(app, job, tmp_path, monkeypatch):
    request = AsyncMock()
    for module in (cls, klines):
        monkeypatch.setattr(module, "request", request)
    for args in (
        {"start": "2025-01-01"},
        {"start": "2025-01-02", "end": "2025-01-01"},
        {"start": "2025-01-01", "end": "2025-01-02", "days": 1},
    ):
        result = await app.call(job, **args)
        assert result.metadata["error"]["code"] == "invalid_request"
    denied = Caller("reader", {job: {"targets": ["other"]}})
    assert not (await app.job_manager.call(job, {}, denied)).success
    request.assert_not_awaited()
    assert not (tmp_path / "resource").exists()


async def test_missing_candles_do_not_publish_a_partial_file(app, tmp_path, monkeypatch):
    monkeypatch.setattr(klines, "request", AsyncMock(return_value=[]))
    result = await app.call("binance_klines_download", days=1)
    assert result.metadata["error"]["code"] == "incomplete_klines"
    assert not list(tmp_path.rglob("*.parquet"))
