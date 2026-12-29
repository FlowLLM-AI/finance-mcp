"""News history, provider isolation and schedule selection."""

import json
from datetime import datetime
from unittest.mock import AsyncMock

from finance_mcp import FinanceMcpApp
from finance_mcp.core import http
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.providers.news import cls, rolling

from .scheduling import tick


def rss(title="first", key="a"):
    return f"""<rss><channel><item><guid>{key}</guid><title>{title}</title>
    <link>https://example.org/{key}</link><pubDate>Tue, 10 Dec 2024 19:00:00 GMT</pubDate>
    </item></channel></rss>""".encode()


async def test_revision_cursor_cutoff_and_recovery(app, monkeypatch, tmp_path):
    provider = AsyncMock(return_value=rss())
    monkeypatch.setattr(http, "request", provider)

    async def poll():
        return (await app.call("news_download", sources=["fed"])).answer[0]

    async def read(**params):
        return (await app.call("news_read", source="fed", **params)).answer

    async def changes(**params):
        return (await app.call("news_read_changes", source="fed", **params)).answer

    assert (await read(as_of="2024-12-12T00:00:00+08:00"))["status"] == "insufficient_history"
    assert (await poll())["inserted"] == 1
    first = await changes(cursor="")
    item = first["items"][0]
    assert item["published_at"] == "2024-12-11T03:00:00+08:00"
    provider.return_value = rss("corrected")
    assert (await poll())["updated"] == 1
    current = (await changes(cursor=first["next_cursor"]))["items"]
    assert current[0]["first_seen_at"] == item["received_at"]
    assert current[0]["title"] == "corrected"
    assert (await read(as_of=item["received_at"]))["items"] == [item]
    assert (await read(start="2024-12-11", end="2024-12-12"))["items"] == current
    assert (await read(start="2024-12-10", end="2024-12-11"))["items"] == []
    next(tmp_path.rglob("fetch.json")).unlink()
    assert (await poll())["unchanged"] == 1
    provider.return_value = rss("different", "b")
    assert (await poll())["possible_gap"]
    assert (await app.call("news_catalog")).answer["fed"]["possible_gap"]
    assert len((await changes(cursor=""))["items"]) == 3


async def test_invalid_sources_and_unsupported_ranges_before_io(app, monkeypatch):
    request = AsyncMock()
    monkeypatch.setattr(http, "request", request)
    monkeypatch.setattr(cls, "request", request)
    job = "news_download"
    assert not (await app.call(job, sources=["cls", "unknown"])).success
    for fields in (
        {},
        {"cursor": "", "days": 1},
        {"cursor": "", "consumer": "desk"},
        {"consumer": "  "},
        {"cursor": 0},
        {"cursor": "not-a-cursor"},
    ):
        assert not (await app.call("news_read_changes", source="fed", **fields)).success
    result = await app.call(job, sources=["cls", "fed"], days=1)
    assert result.metadata["error"]["code"] == "history_unavailable"
    for fields in (
        {"cursor": ""},
        {"consumer": "desk"},
        {"consumer": "desk", "cursor": ""},
        {"as_of": "2026-01-02"},
        {"scheduled_day": "2026-01-02"},
    ):
        assert not (await app.call("news_read", source="fed", **fields)).success
    for value in (0, "2026-01-02T00:00:00", "2026-02-30"):
        result = await app.call("news_read", source="nbs_calendar", scheduled_day=value)
        assert result.metadata["error"]["code"] == "invalid_request"
    request.assert_not_awaited()


async def test_cls_backfill_does_not_move_the_poll_cursor_or_skip_startup(tmp_path, monkeypatch):
    stamp = "2024-01-01T10:00:00+08:00"
    fetch = AsyncMock(return_value=[{"news_id": "old", "published_at": stamp, "modified_at": stamp}])
    monkeypatch.setattr(cls, "download", fetch)
    job = "news_poll_cron"
    config = {
        "enabled": True,
        "steps": [
            {
                "backend": "scheduled_news_download_step",
                "refs": {"providers": ["cls"]},
                "settings": {"batch": {"sources": ["cls"]}},
            }
        ],
    }
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, jobs={job: config}) as service:
        backfill = await service.call("news_download", sources=["cls"], start="2024-01-01", end="2024-01-02")
        assert backfill.success
        manager = service.job_manager
        assert (await tick(manager, job, "init")).success
        assert fetch.await_count == 2
        assert fetch.await_args is not None
        assert fetch.await_args.kwargs["recent"] == {}
        assert (await tick(manager, job, "init")).answer == []


async def test_nbs_without_calendar_uses_hourly_polling(tmp_path, monkeypatch):
    fetch = AsyncMock(return_value=[])
    monkeypatch.setattr(rolling, "download", fetch)
    job = "news_poll_cron"
    step = {
        "backend": "scheduled_news_download_step",
        "refs": {"providers": ["nbs"]},
        "settings": {"batch": {"sources": ["nbs"]}},
    }
    async with FinanceMcpApp(
        workspace={"root": str(tmp_path)},
        jobs={job: {"steps": [step]}},
    ) as service:
        skipped = await tick(service.job_manager, job, due="2026-01-07T10:05:00+08:00")
        assert skipped.success
        assert skipped.answer == []
        fetch.assert_not_awaited()
        assert (await service.call("news_catalog")).answer["nbs"]["last_success"] is None
        collected = await tick(service.job_manager, job, due="2026-01-07T11:00:00+08:00")
        assert collected.success
        assert collected.answer[0]["inserted"] == 0
        fetch.assert_awaited_once()
        assert (await service.call("news_catalog")).answer["nbs"]["last_success"] is not None


async def test_rollover_partial_failure_and_date_precision(app, monkeypatch):
    notice = {"title": "release", "link": "https://example.org/release", "date": "2025-01-02"}
    payload = {"header": {"success": True}, "result": {"records": [notice]}}
    monkeypatch.setattr(http, "request", AsyncMock(side_effect=[b"bad", payload]))
    result = await app.call("news_download", sources=["ecb", "hkma"])
    assert result.metadata["failures"][0]["error"] == "invalid_news_feed"
    assert result.metadata["completed"][0]["inserted"] == 1
    item = (await app.call("news_read", source="hkma")).answer["items"][0]
    assert item["time_precision"] == "day"
    assert item["published_at"] == "2025-01-02"


def calendar(day):
    blanks = '<td rowspan="2"></td>' * 11
    return f"""<html>2025年国家统计局主要统计信息发布日程表<table>
    <tr><td>1</td><td>CPI</td><td>{day}/</td>{blanks}</tr>
    <tr><td>10:00</td></tr></table></html>""".encode()


async def test_rescheduled_calendar_and_cross_month_meeting(app, monkeypatch):
    fomc = b"""<section><div><h4>2025 FOMC Meetings</h4></div>
    <div class="fomc-meeting__month">Jan/Feb</div><div>31-1*</div></section>"""
    provider = AsyncMock(side_effect=[calendar(7), fomc, calendar(9)])
    monkeypatch.setattr(http, "request", provider)
    assert (await app.call("news_download", sources=["nbs_calendar", "fomc_calendar"])).success
    result = await app.call("news_download", sources=["nbs_calendar"])
    assert result.answer[0]["updated"] == 1
    for source, day, count in (
        ("nbs_calendar", "2025-01-07", 0),
        ("nbs_calendar", "2025-01-09", 1),
        ("fomc_calendar", "2025-02-01", 1),
    ):
        result = await app.call("news_read", source=source, scheduled_day=day)
        assert len(result.answer["items"]) == count


async def test_poll_schedule_reports_startup_failures_and_keeps_selecting_due_sources(app, monkeypatch):
    job = "news_poll_cron"
    monkeypatch.setattr(http, "request", AsyncMock(return_value=calendar(7)))
    assert (await app.call("news_download", sources=["nbs_calendar"])).success
    poll = AsyncMock(side_effect=ProviderError("provider_busy"))
    monkeypatch.setattr(rolling, "download", poll)
    monkeypatch.setattr(cls, "download", poll)
    manager = app.job_manager
    init = await tick(manager, job, "init")
    assert not init.success
    assert init.metadata["error"]["code"] == "collection_failed"
    assert len(init.metadata["failures"]) == 7
    assert init.metadata["completed"] == []
    for minute, expected in [
        (5, ["cls", "nbs"]),
        (15, ["cls", "ecb", "coindesk"]),
        (30, ["cls", "fed", "ecb", "hkma", "chinanews", "coindesk"]),
    ]:
        due = datetime(2025, 1, 7, 10, minute, tzinfo=SHANGHAI).isoformat()
        result = await tick(manager, job, "scheduled", due)
        assert [item["source"] for item in result.metadata["failures"]] == expected


async def test_interrupted_index_publication_recovers_from_journal(app, monkeypatch, tmp_path):
    fetch = AsyncMock(return_value=rss())
    monkeypatch.setattr(http, "request", fetch)
    assert (await app.call("news_download", sources=["fed"])).success
    journal = next((tmp_path / "resource/news/fed").rglob("*.jsonl"))
    original = json.loads(journal.read_bytes())
    edited = {**original, "title": "correction", "received_at": original["received_at"]}
    with journal.open("a") as stream:
        stream.write(json.dumps(edited) + chr(10))
    index = next(tmp_path.rglob("index.sqlite3"))
    untouched = index.read_bytes()
    assert (await app.call("news_read", source="fed")).answer["items"] == [edited]
    assert index.read_bytes() == untouched
    fetch.return_value = rss("correction")
    assert (await app.call("news_download", sources=["fed"])).answer[0]["unchanged"] == 1
    index.unlink()
    assert (await app.call("news_read", source="fed")).answer["items"] == [edited]
    assert not index.exists()
    assert (await app.call("news_download", sources=["fed"])).answer[0]["unchanged"] == 1
    assert index.is_file()


async def test_independent_cursor_and_consumer_resume_after_restart(tmp_path, monkeypatch):
    provider = AsyncMock(return_value=rss())
    monkeypatch.setattr(http, "request", provider)
    workspace = {"root": str(tmp_path)}
    async with FinanceMcpApp(workspace=workspace) as app:
        assert (await app.call("news_download", sources=["fed"])).success
        assert (await app.call("news_read", source="fed")).success
        page = (await app.call("news_read_changes", source="fed", cursor="")).answer
        assert not list(tmp_path.rglob("cursors.json"))
        assert (await app.call("news_read_changes", source="fed", consumer="one")).answer == page
        provider.return_value = rss("revised")
        assert (await app.call("news_download", sources=["fed"])).success
        assert (await app.call("news_read", source="fed")).answer["items"][0]["title"] == "revised"
    async with FinanceMcpApp(workspace=workspace) as app:
        update = (await app.call("news_read_changes", source="fed", cursor=page["next_cursor"])).answer
        assert [item["title"] for item in update["items"]] == ["revised"]
        assert (await app.call("news_read_changes", source="fed", consumer="one")).answer == update
        empty = (await app.call("news_read_changes", source="fed", consumer="one")).answer
        assert empty["items"] == []
        assert empty["next_cursor"] == update["next_cursor"]
        original = (await app.call("news_read_changes", source="fed", consumer="two", limit=1)).answer
        assert original == page
