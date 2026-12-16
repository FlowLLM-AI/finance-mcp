"""Persist real pages and checkpoints in a fresh workspace for each test."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from finance_mcp.components.connector import (
    CleanupRequest,
    JournalRunStore,
    LocalStorageOp,
    Resource,
    ResourceKey,
    TimeWindowConnector,
    TimeWindowRequest,
    WindowPage,
    cleanup,
    time_window,
)
from finance_mcp.components.connector.delivery import deliver
from finance_mcp.components.connector.ports import EventHook
from finance_mcp.utils.http import ProviderError

START = datetime(2025, 1, 1, tzinfo=UTC)
END = START + timedelta(days=1)


@pytest.fixture
def feed(tmp_path):
    hook = AsyncMock(spec=EventHook)
    hook.deliver.return_value = {"id": "receipt"}
    return TimeWindowConnector(
        name="news",
        storage_op=LocalStorageOp(workspace=tmp_path),
        run_store=JournalRunStore(workspace=tmp_path),
        event_hook=hook,
        retention_days=1,
    )


def window(**options):
    return TimeWindowRequest(connector="news", start=START, end=END, **options)


def article(revision):
    key = ResourceKey("news", "article", revision)
    item = Resource(key=key, body={"text": revision}, published_at=START, replayable=True)
    return WindowPage(items=(item,), complete_through=END)


async def test_replay_and_revisions_survive_index_rebuild(feed):
    fetch = AsyncMock(return_value=article("original"))
    request = window(mode="backfill")
    first = await feed.collect(request, scope=None, fetch_window=fetch)
    assert first.created == 1
    assert await feed.collect(request, scope=None, fetch_window=fetch) == first
    assert await feed.history_window("default", END, scope=None) is None
    fetch.assert_awaited_once()

    assert (await feed.collect(window(), scope=None, fetch_window=fetch)).reused == 1
    fetch.return_value = article("edited")
    assert (await feed.collect(window(), scope=None, fetch_window=fetch)).created == 1

    store = feed.open_store(None)
    (store.root / "index.db").unlink()
    storage = feed.storage_op.open("news", None)
    items = store.items(START.timestamp(), END.timestamp(), 10)
    assert len(items) == 2
    assert {(await storage.read(item))["text"] for item in items} == {"original", "edited"}
    assert (await feed.position("default", "incremental", scope=None)).anchor == END


async def test_provider_rejection_stays_non_retryable_in_the_journal(feed):
    fetch = AsyncMock(side_effect=ProviderError("provider_http_400", retryable=False))
    request = window()
    result = await feed.collect(request, scope=None, fetch_window=fetch)
    assert result.error == {"code": "provider_http_400", "retryable": False}
    assert await feed.collect(request, scope=None) == result


async def test_retry_starts_at_first_unfinished_page(feed):
    fetch = AsyncMock(
        side_effect=[
            WindowPage(next_token="next", has_more=True),
            TimeoutError("private provider message"),
            article("last"),
        ]
    )
    failed = await feed.collect(window(), scope=None, fetch_window=fetch)
    assert failed.status == "failed"
    assert failed.gaps == [(START, END)]
    assert "private provider message" not in failed.model_dump_json()
    retry = await feed.collect(window(), scope=None, fetch_window=fetch)
    assert retry.created == 1
    assert not retry.gaps
    assert [call.args[0].page_token for call in fetch.await_args_list] == [None, "next", "next"]


@pytest.mark.parametrize("mode", ["incremental", "backfill"])
async def test_scheduled_pagination_resumes_before_the_window_moves(feed, monkeypatch, mode):
    async def tick(minute):
        monkeypatch.setattr(time_window, "utcnow", lambda: END + timedelta(minutes=minute))
        return await feed.build_request(
            run_id=f"tick{minute}",
            stream="default",
            phase="scheduled",
            mode=mode,
            boundary=lambda t: t,
            scope=None,
            page_limit=1,
        )

    fetch = AsyncMock(side_effect=[WindowPage(next_token="next", has_more=True), article("last")])
    first = await feed.collect(await tick(0), scope=None, fetch_window=fetch)
    assert first.has_more
    if mode == "backfill":
        assert await feed.history_window("default", END + timedelta(days=1), scope=None) == (
            END,
            END + timedelta(days=1),
        )
    resumed = await feed.collect(await tick(1), scope=None, fetch_window=fetch)
    assert fetch.await_args_list[1].args[0].page_token == "next"
    assert resumed.covered == [(START, END)]
    assert not resumed.has_more
    assert (await tick(2)).end == END + timedelta(minutes=2)


async def test_recovery_marks_only_abandoned_runs_and_only_once(feed):
    store = feed.open_store(None)
    request = window()
    async with store.run(request):
        store.recover()
        assert store.result(request.run_id) is None
    store.recover()
    store.recover()
    (event,) = await store.pending(limit=10)
    assert event.metadata.error["code"] == "interrupted"
    assert event.metadata.gaps == [(START, END)]
    assert await feed.collect(request, scope=None) == event.metadata


async def test_delivery_retry_and_cleanup_require_consumer_receipt(feed, monkeypatch):
    hook = feed.event_hook
    hook.deliver.side_effect = [OSError(), {"id": "receipt"}]
    result = await feed.collect(
        window(phase="scheduled"), scope=None, fetch_window=AsyncMock(return_value=article("v1"))
    )
    store = feed.open_store(None)
    event = store.result(result.run_id)
    assert store.delivery(event.event_id)["state"] == "pending"
    assert await deliver(store, hook, event)

    (item,) = store.items(START.timestamp(), END.timestamp(), 10)
    key = item.key.digest()
    monkeypatch.setattr(cleanup, "utcnow", lambda: item.saved_at + timedelta(days=2))
    execute = CleanupRequest(dry_run=False)
    assert (await feed.cleanup(execute, scope=None)).skipped == [key]
    store.consume(event.event_id)
    assert (await feed.cleanup(CleanupRequest(), scope=None)).candidates == [key]
    storage = feed.storage_op.open("news", None)
    assert await storage.verify(item)
    assert (await feed.cleanup(execute, scope=None)).deleted == [key]
    assert not await storage.verify(item)
    replay = await feed.collect(window(), scope=None, fetch_window=AsyncMock(return_value=article("v1")))
    assert replay.created == 0
    assert replay.reused == 1
    (store.root / "index.db").unlink()
    assert not store.items(START.timestamp(), END.timestamp(), 10)
    assert not await storage.verify(item)
