"""Exercise the real jobs against synthetic provider responses and local files."""

import asyncio
import json
import re
import shlex
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from importlib.resources import files
from unittest.mock import AsyncMock, Mock

import httpx
import pandas as pd
import pytest
import yaml
from flowllm.config import parse
from flowllm.core import Caller
from flowllm.services import Access

from finance_mcp import FinanceMcpApp, load_skill
from finance_mcp.components.market import binance
from finance_mcp.components.news import cls
from finance_mcp.steps.shared import collection
from finance_mcp.utils import http


@pytest.fixture
async def app(tmp_path):
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as application:
        yield application


def test_bundled_skill_locales():
    assert load_skill() == load_skill("en-US")
    assert load_skill("zh_CN") == load_skill("zh")
    with pytest.raises(ValueError, match="locale"):
        load_skill("../other")
    english, chinese = load_skill("en"), load_skill("zh")
    assert not re.search(r"[\u4e00-\u9fff]", english)
    assert re.search(r"[\u4e00-\u9fff]", chinese)
    assert re.findall(r"^finance-mcp .+$", english, re.MULTILINE) == re.findall(
        r"^finance-mcp .+$", chinese.replace("language=zh", "language=en"), re.MULTILINE
    )


@pytest.mark.parametrize(("language", "directory"), [("en", "finance-mcp"), ("zh", "finance-mcp_zh")])
async def test_bundled_skill_examples_match_published_jobs(app, language, directory):
    """Validate the packaged instructions without downloading or advancing a cursor."""
    source = (
        files("finance_mcp").joinpath("builtin", "skills", directory, "SKILL.md").read_text(encoding="utf-8")
    )
    header, body = source.removeprefix("---\n").split("\n---\n", 1)
    metadata = yaml.safe_load(header)
    assert metadata["name"] == "finance-mcp"
    assert bool(re.search(r"[\u4e00-\u9fff]", metadata["description"])) == (language == "zh")
    skill = load_skill(language)
    assert skill == body.strip()
    assert f"/docs/{language}/tools/" in skill
    caller = Caller(protocol="http")
    jobs = app.job_manager.public(caller)
    commands = []
    for example in re.findall(r"^finance-mcp (.+)$", skill, re.MULTILINE):
        name, *args = shlex.split(example)
        params = parse(args)
        jobs[name].prepare_call(params, caller)
        commands.append((name, params))
    assert {name for name, _ in commands} >= {
        name for name in jobs if name.startswith(("news_", "market_", "tushare_"))
    }
    assert {args["language"] for name, args in commands if name == "build_skill"} == {language}
    tool = json.loads(skill.split("```json\n")[1].split("```")[0])
    mcp = Caller(protocol="mcp")
    assert (tool["name"], tool["arguments"]) in commands
    app.job_manager.public(mcp)[tool["name"]].prepare_call(tool["arguments"], mcp)


async def test_skill_language_and_localized_job_examples(app):
    default = await app.call("build_skill")
    chinese = await app.call("build_skill", language="zh")
    assert default.success
    assert chinese.success
    assert default.metadata["language"] == "en"
    assert chinese.metadata["language"] == "zh"
    assert "timezone-aware" in default.answer
    assert "带时区" not in default.answer
    assert "带时区" in chinese.answer
    assert "timezone-aware" not in chinese.answer
    published = {
        name
        for name, job in app.config.jobs.items()
        if name.startswith(("news_", "market_", "tushare_")) and job.exposure == "tool"
    }
    assert published
    for name in published:
        job = app.config.jobs[name]
        assert job.description in default.answer
        assert job.description not in chinese.answer
        assert job.description_zh in chinese.answer
        assert job.description_zh not in default.answer
    for guide in (default, chinese):
        headings = re.findall(r"^### `finance-mcp (.+)`$", guide.answer, re.MULTILINE)
        examples = {}
        for heading in headings:
            job, *args = shlex.split(heading)
            if args:
                examples[job] = parse(args)
        assert examples == app.config.skill.examples
        assert examples["tushare_read"]["partition"] == "20261218"
    assert not (await app.call("build_skill", language="fr")).success


async def test_request_language_overrides_config_without_changing_it(tmp_path):
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, skill={"language": "zh"}) as app:
        caller = Caller(protocol="http", rules={"build_skill": {}, "news_read": {}})
        for args, expected in [({}, "zh"), ({"language": "en"}, "en"), ({}, "zh")]:
            guide = await app.job_manager.call("build_skill", args, caller)
            assert guide.success
            assert guide.metadata["language"] == expected
            assert ("按截止时间读取快讯" in guide.answer) == (expected == "zh")
            assert "finance-mcp news_read" in guide.answer
            assert "market_read" not in guide.answer
            assert "news_download" not in guide.answer
            assert "source=cls" not in guide.answer
            assert "timezone-aware" not in guide.answer
            assert "带时区" not in guide.answer
            assert "127.0.0.1" not in guide.answer


@pytest.mark.parametrize(
    "name", ["news_poll_cron", "market_minutes_cron", "market_spot_cron", "tushare_daily_cron"]
)
def test_fixed_batches_require_valid_settings(name):
    job = FinanceMcpApp.plan({}).config.jobs[name].model_dump()
    job["steps"][0]["settings"]["batch"] = {}
    with pytest.raises(ValueError, match=rf"jobs\.{name}\.steps\.0\.settings\.batch\."):
        FinanceMcpApp.plan({"jobs": {name: job}})


async def test_default_collection_jobs(app):
    for name in (
        "news_poll_cron",
        "news_calendar_cron",
        "market_minutes_cron",
        "market_daily_cron",
        "market_check_cron",
        "market_spot_cron",
    ):
        config = app.config.schedules[name]
        assert config.enabled
        assert config.init_job in app.config.jobs
        assert app.config.jobs[config.job].exposure == "internal"
        assert config.timezone == "Asia/Shanghai"
        assert name in app.job_manager.jobs


@pytest.mark.parametrize("protocol", ["http", "mcp"])
async def test_loopback_publishes_data_jobs_without_credentials(app, monkeypatch, protocol):
    monkeypatch.delenv("FLOWLLM_TOKEN", raising=False)
    caller = Access(app).authenticate({}, protocol)
    jobs = app.job_manager.public(caller)
    assert {"news_read", "news_catalog", "market_catalog", "market_read", "market_coverage"} <= jobs.keys()
    assert (
        not {
            "news_download",
            "market_download",
            "market_realtime",
            "news_poll_cron",
            "market_minutes_cron",
            "manage_service",
            "manage_task",
        }
        & jobs.keys()
    )
    read = await app.job_manager.call("news_read", {"source": "cls", "limit": 5}, caller)
    assert read.success
    assert read.answer == {"items": []}
    guide = await app.job_manager.call("build_skill", {"language": "zh"}, caller)
    assert guide.success
    assert "finance-mcp news_read" in guide.answer
    assert "按截止时间读取快讯" in guide.answer
    assert "news_download" not in guide.answer
    assert "| 参数 | 类型 |" in guide.answer


@pytest.mark.parametrize("limit", [True, 2.0, 10**24])
async def test_invalid_limit_does_not_advance_a_reader(app, tmp_path, limit):
    result = await app.call("news_read", source="cls", limit=limit, consumer="desk")
    assert result.metadata["error"]["code"] == "invalid_request"
    assert not (tmp_path / "resource/news/.state/cls/cursors.json").exists()


async def test_news_revisions_keep_reader_positions(app, tmp_path, monkeypatch):
    # Two different stories at the same Shanghai midnight, with one repeated ID.
    stamp = int(datetime(2025, 1, 1, 16, tzinfo=UTC).timestamp())
    first = {"id": 1, "ctime": stamp, "content": "original"}
    second = {**first, "id": 2, "content": "second"}
    page = {"errno": 0, "data": {"roll_data": [second, first, first]}}
    monkeypatch.setattr(cls, "request", AsyncMock(return_value=page))

    async def download():
        return await app.call("news_download", sources=["cls"], start="2025-01-02", end="2025-01-03")

    one, two = await asyncio.gather(download(), download())
    assert sorted([one.answer[0]["inserted"], two.answer[0]["inserted"]]) == [0, 2]
    assert len(list((tmp_path / "resource/news/cls").glob("*/*.jsonl"))) == 1

    async def read(**options):
        result = await app.call("news_read", source="cls", **options)
        assert result.success
        return [item["content"] for item in result.answer["items"]]

    assert await read(limit=1) == ["second"]
    assert await read(consumer="desk", limit=1) == ["original"]
    first.update(content="edited", modified_time=stamp + 1)
    now = datetime.fromtimestamp(stamp, UTC) + timedelta(hours=24)
    monkeypatch.setattr(collection, "clock", lambda ctx: now)
    update = await app.call("news_download", sources=["cls"])
    assert {"inserted": 0, "updated": 1, "unchanged": 1}.items() <= update.answer[0].items()
    assert await read(consumer="desk") == ["second", "edited"]
    assert await read(consumer="other") == ["original", "second", "edited"]
    assert await read() == ["second", "edited"]


async def test_news_keeps_latest_revision_within_one_download(app, monkeypatch):
    stamp = int(datetime(2025, 1, 1, 16, tzinfo=UTC).timestamp())
    old = {"id": 1, "ctime": stamp, "content": "draft"}
    new = {**old, "modified_time": stamp + 60, "content": "corrected"}
    page = {"errno": 0, "data": {"roll_data": [old, new, old]}}
    monkeypatch.setattr(cls, "request", AsyncMock(return_value=page))
    result = await app.call("news_download", sources=["cls"], start="2025-01-02", end="2025-01-03")
    assert {"inserted": 1, "updated": 0, "unchanged": 0}.items() <= result.answer[0].items()
    read = await app.call("news_read", source="cls")
    assert [item["content"] for item in read.answer["items"]] == ["corrected"]


@pytest.mark.parametrize("bad", [{"ctime": 0}, {"ctime": True}, {"id": 1.5}])
async def test_invalid_article_cannot_end_pagination_or_replace_another_id(app, tmp_path, monkeypatch, bad):
    stamp = int(datetime(2025, 1, 2, tzinfo=UTC).timestamp())
    first = {"id": "1", "ctime": str(stamp), "content": "valid"}
    rows = [first, {**first, "id": 2, "content": "invalid", **bad}]
    monkeypatch.setattr(cls, "request", AsyncMock(return_value={"errno": 0, "data": {"roll_data": rows}}))
    result = await app.call("news_download", sources=["cls"], start="2025-01-02", end="2025-01-03")
    assert result.metadata["error"]["code"] == "invalid_cls_news"
    assert not list((tmp_path / "resource/news/cls").rglob("*.jsonl"))


@pytest.mark.parametrize("job", ["news_download", "market_download"])
@pytest.mark.parametrize(
    ("status", "code", "retryable"), [(400, "provider_http_400", False), (429, "provider_busy", True)]
)
async def test_provider_retries_match_job_errors(app, monkeypatch, job, status, code, retryable):
    send = AsyncMock(return_value=httpx.Response(status))
    monkeypatch.setattr(httpx.AsyncClient, "request", send)
    monkeypatch.setattr(http.asyncio, "sleep", AsyncMock())
    result = await app.call(job, days=1, **options(job))
    error = result.metadata["error"]
    assert error["code"] == code
    assert error["retryable"] is retryable
    assert send.await_count == (3 if retryable else 1)


def options(job):
    return {"sources": ["cls"]} if job == "news_download" else {"datasets": ["binance_1min"]}


def candle_page(params, trades):
    return [
        [t, "1", "2", "1", "2", "3", t + 59_999, "6", trades.get(t, 4), "1", "2", "0"]
        for t in range(params["startTime"], params["endTime"], 60_000)
    ]


async def test_candles_merge_by_utc_minute_across_pages_and_days(app, tmp_path, monkeypatch):
    trades = {}

    async def candles(method, url, *, params):
        return candle_page(params, trades)

    monkeypatch.setattr(binance, "request", candles)
    job = "market_download"
    period = {"datasets": ["binance_1min"], "start": "2025-01-01", "end": "2025-01-03"}
    result = await app.call(job, **period)
    assert result.success
    assert result.answer[0]["files"] == [
        "binance_1min/BTCUSDT/2025/20250101.parquet",
        "binance_1min/BTCUSDT/2025/20250102.parquet",
    ]
    root = tmp_path / "resource/market"
    for day, file in enumerate(result.answer[0]["files"], 1):
        bars = pd.read_parquet(root / file)
        expected = pd.date_range(datetime(2025, 1, day, tzinfo=UTC), periods=1440, freq="min")
        assert list(bars.open_time) == list(expected)
    repeat = await app.call(job, **period)
    assert repeat.answer[0]["rows"] == 2880
    assert repeat.answer[0]["files"] == []
    trades[int(datetime(2025, 1, 2, tzinfo=UTC).timestamp() * 1000)] = 5
    revised = await app.call(job, **period)
    assert revised.answer[0]["files"] == ["binance_1min/BTCUSDT/2025/20250102.parquet"]
    bars = pd.read_parquet(root / "binance_1min/BTCUSDT/2025/20250102.parquet")
    assert len(bars) == 1440
    assert bars.trade_count.iloc[0] == 5


@pytest.mark.parametrize("job", ["news_download", "market_download"])
async def test_reject_invalid_ranges_and_denied_targets_before_io(app, job, tmp_path, monkeypatch):
    request = AsyncMock()
    for module in (cls, binance):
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
        result = await app.call(job, **args, **options(job))
        assert result.metadata["error"]["code"] == "invalid_request"
    denied = Caller("reader", {job: {"targets": ["other"]}})
    assert not (await app.job_manager.call(job, options(job), denied)).success
    request.assert_not_awaited()
    assert not (tmp_path / "resource").exists()


@pytest.mark.parametrize(("column", "value"), [(4, "3"), (5, "-1"), (7, "NaN"), (8, True), (8, -1)])
async def test_invalid_candles_do_not_reach_parquet(app, tmp_path, monkeypatch, column, value):
    async def candles(method, url, *, params):
        rows = candle_page(params, {})
        rows[-1][column] = value
        return rows

    monkeypatch.setattr(binance, "request", candles)
    result = await app.call("market_download", datasets=["binance_1min"], days=1)
    assert result.metadata["error"]["code"] == "invalid_kline"
    assert not list(tmp_path.rglob("*.parquet"))


async def test_missing_candles_do_not_publish_a_partial_file(app, tmp_path, monkeypatch):
    monkeypatch.setattr(binance, "request", AsyncMock(return_value=[]))
    result = await app.call("market_download", datasets=["binance_1min"], days=1)
    assert result.metadata["error"]["code"] == "incomplete_klines"
    assert not list(tmp_path.rglob("*.parquet"))


async def test_live_daily_candle_uses_one_shanghai_day(monkeypatch):
    start = datetime(2025, 1, 1, 16, tzinfo=UTC)
    clock = Mock(wraps=datetime)
    clock.now.side_effect = lambda tz: start.replace(minute=1).astimezone(tz)
    monkeypatch.setattr(binance, "datetime", clock)
    ms = int(start.timestamp()) * 1000
    row = [ms, "100", "106", "90", "105.01", "1", ms + 86_399_999, "100", 2, "1", "1", "0"]
    fetch = AsyncMock(return_value=[row])
    monkeypatch.setattr(binance, "request", fetch)

    async def download(symbol="BTCUSDT"):
        return await binance.current_day(symbol)

    candle = await download("ETHUSDT")
    fetch.assert_awaited_once_with(
        "GET", binance.URL, params={"symbol": "ETHUSDT", "interval": "1d", "timeZone": "8", "limit": 1}
    )
    assert candle["symbol"] == "ETHUSDT"
    assert candle["closed"] is False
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


async def test_reader_token_filters_sources_and_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWS_TOKEN", "test-reader")
    reader = {"targets": ["cls"]}
    access = {
        "tokens": {"NEWS_TOKEN": "reader"},
        "roles": {"reader": {"jobs": {"news_catalog": reader, "news_read": reader}}},
    }
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, access=access) as service:
        caller = Access(service).authenticate({"authorization": "Bearer test-reader"}, "mcp")
        manager = service.job_manager
        assert set(manager.public(caller)) == {"news_catalog", "news_read"}
        catalog = await manager.call("news_catalog", {}, caller)
        assert catalog.success
        assert set(catalog.answer) == {"cls"}
        denied = await manager.call("news_read", {"source": "fed"}, caller)
        assert not denied.success
        assert denied.metadata["error"]["code"] == "not_found"
