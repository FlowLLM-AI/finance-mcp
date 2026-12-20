"""Exercise the real jobs against synthetic provider responses and local files."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import httpx
import pandas as pd
import pytest
from flowllm.core import Caller
from flowllm.services import Access

from finance_mcp import FinanceMcpApp
from finance_mcp.steps import binance_klines as klines
from finance_mcp.steps import cls_news as cls
from finance_mcp.utils import http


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
    assert app.config.jobs["cls_news_read"].description in guide.answer
    assert "| 参数 | 类型 |" in guide.answer


@pytest.mark.parametrize("limit", [True, 2.0, 10**24])
async def test_invalid_limit_does_not_advance_a_reader(app, tmp_path, limit):
    result = await app.call("cls_news_read", limit=limit, consumer="desk")
    assert result.metadata["error"]["code"] == "invalid_request"
    assert not (tmp_path / "resource/cls_news/cursors.json").exists()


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


@pytest.mark.parametrize("bad", [{"ctime": 0}, {"ctime": True}, {"id": 1.5}])
async def test_invalid_article_cannot_end_pagination_or_replace_another_id(app, tmp_path, monkeypatch, bad):
    stamp = int(datetime(2025, 1, 2, tzinfo=UTC).timestamp())
    first = {"id": "1", "ctime": str(stamp), "content": "valid"}
    rows = [first, {**first, "id": 2, "content": "invalid", **bad}]
    monkeypatch.setattr(cls, "request", AsyncMock(return_value={"errno": 0, "data": {"roll_data": rows}}))
    result = await app.call("cls_news_download", start="2025-01-02", end="2025-01-03")
    assert result.metadata["error"]["code"] == "invalid_cls_news"
    assert not list(tmp_path.rglob("*.jsonl"))


@pytest.mark.parametrize("job", ["cls_news_download", "binance_klines_download"])
@pytest.mark.parametrize(
    ("status", "code", "retryable"), [(400, "provider_http_400", False), (429, "provider_busy", True)]
)
async def test_provider_retries_match_job_errors(app, monkeypatch, job, status, code, retryable):
    send = AsyncMock(return_value=httpx.Response(status))
    monkeypatch.setattr(httpx.AsyncClient, "request", send)
    monkeypatch.setattr(http.asyncio, "sleep", AsyncMock())
    result = await app.call(job, days=1)
    error = result.metadata["error"]
    assert error["code"] == code
    assert error["retryable"] is retryable
    assert send.await_count == (3 if retryable else 1)


def candle_page(params, trades):
    return [
        [t, "1", "2", "1", "2", "3", t + 59_999, "6", trades.get(t, 4), "1", "2", "0"]
        for t in range(params["startTime"], params["endTime"], 60_000)
    ]


async def test_candles_merge_by_utc_minute_across_pages_and_days(app, tmp_path, monkeypatch):
    trades = {}

    async def candles(method, url, *, params):
        return candle_page(params, trades)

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
        {"days": True},
        {"days": 2.0},
        {"start": 0, "end": 86400},
        {"start": "2025-01-01T00:00:00", "end": "2025-01-02"},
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


@pytest.mark.parametrize(("column", "value"), [(4, "3"), (5, "-1"), (7, "NaN"), (8, True), (8, -1)])
async def test_invalid_candles_do_not_reach_parquet(app, tmp_path, monkeypatch, column, value):
    async def candles(method, url, *, params):
        rows = candle_page(params, {})
        rows[-1][column] = value
        return rows

    monkeypatch.setattr(klines, "request", candles)
    result = await app.call("binance_klines_download", days=1)
    assert result.metadata["error"]["code"] == "invalid_kline"
    assert not list(tmp_path.rglob("*.parquet"))


async def test_missing_candles_do_not_publish_a_partial_file(app, tmp_path, monkeypatch):
    monkeypatch.setattr(klines, "request", AsyncMock(return_value=[]))
    result = await app.call("binance_klines_download", days=1)
    assert result.metadata["error"]["code"] == "incomplete_klines"
    assert not list(tmp_path.rglob("*.parquet"))


async def test_live_daily_candle_uses_one_shanghai_day(monkeypatch):
    start = datetime(2025, 1, 1, 16, tzinfo=UTC)
    clock = Mock(wraps=datetime)
    clock.now.side_effect = lambda tz: start.replace(minute=1).astimezone(tz)
    monkeypatch.setattr(klines, "datetime", clock)
    ms = int(start.timestamp()) * 1000
    row = [ms, "100", "106", "90", "105.01", "1", ms + 86_399_999, "100", 2, "1", "1", "0"]
    fetch = AsyncMock(return_value=[row])
    monkeypatch.setattr(klines, "request", fetch)
    download = klines.BinanceKlinesDownloadStep.download_daily
    candle = await download("ETHUSDT")
    fetch.assert_awaited_once_with(
        "GET", klines.URL, params={"symbol": "ETHUSDT", "interval": "1d", "timeZone": "8", "limit": 1}
    )
    assert str(candle["open_time"]) == "2025-01-02 00:00:00+08:00"
    assert candle["open"] == 100
    assert candle["close"] == Decimal("105.01")
    yesterday = [ms - 86_400_000, *row[1:6], ms - 1, *row[7:]]
    for rows in ([], [row, row], [yesterday]):
        fetch.return_value = rows
        with pytest.raises(http.ProviderError):
            await download()
    for index, value in [(6, ms + 59_999), (4, "NaN"), (3, "0")]:
        invalid = row.copy()
        invalid[index] = value
        fetch.return_value = [invalid]
        with pytest.raises(http.ProviderError):
            await download()
