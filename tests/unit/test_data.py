import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from finance_mcp.components import InboxHook, JournalRunStore, LocalStorageOp
from finance_mcp.data import (
    BaseDataConnector,
    CleanupRequest,
    CollectRequest,
    Page,
    Ports,
    Resource,
    ResourceKey,
    cleanup,
    content_revision,
)
from finance_mcp.data.delivery import deliver

A = datetime(2025, 1, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def batch(**args):
    return CollectRequest(connector="news", start=A, end=A + DAY, **args)


@pytest.fixture
def ports(tmp_path):
    return Ports(LocalStorageOp(tmp_path, "news"), JournalRunStore(tmp_path, "news"), InboxHook(tmp_path))


class Feed(BaseDataConnector):
    def __init__(self):
        self.calls = []
        self.text = "hello"

    async def fetch(self, request):
        self.calls.append(request)
        key = ResourceKey("news", "article-1", content_revision(self.text))
        return Page(
            items=(Resource(key=key, body={"text": self.text}, replayable=True),),
            complete_through=request.window[1],
        )


async def test_overlap_revision_replay_and_rebuild(ports):
    feed = Feed()
    req = batch(mode="backfill")
    one = await feed.collect(req, ports=ports)
    assert one.created == 1
    assert one.status == "succeeded"
    assert await feed.collect(req, ports=ports) == one
    assert (await feed.collect(batch(mode="backfill"), ports=ports)).pages == 0
    assert len(feed.calls) == 1
    assert (await ports.run_store.load("default/incremental")).anchor is None
    assert (await feed.collect(batch(), ports=ports)).reused == 1
    feed.text = "updated"
    assert (await feed.collect(batch(), ports=ports)).created == 1
    store = ports.run_store
    (store.root / "index.db").unlink()
    saved = store.items(0, 1e12, 10)
    assert len(saved) == 2
    assert {(await ports.storage_op.read(item))["text"] for item in saved} == {"hello", "updated"}
    assert (await store.load("default/incremental")).anchor == A + DAY


async def test_interruption_cursor_and_retries(ports):
    class Paged(Feed):
        async def fetch(self, request):
            self.calls.append(request.page_token)
            if not request.page_token:
                return Page(next_token="next", has_more=True)
            if len(self.calls) == 2:
                raise RuntimeError("sensitive text")
            return Page(complete_through=request.window[1])

    feed = Paged()
    failed = await feed.collect(batch(), ports=ports)
    assert failed.status == "failed"
    assert failed.gaps
    assert "sensitive" not in failed.model_dump_json()
    success = await feed.collect(batch(), ports=ports)
    assert success.status == "unchanged"
    assert not success.gaps
    assert feed.calls == [None, "next", "next"]
    assert len(ports.event_hook.list(10, True)) == 2


async def test_custom_hook_and_retry(ports, tmp_path):
    class Hook:
        def __init__(self):
            self.events = []

        async def deliver(self, event):
            self.events.append(event)
            if len(self.events) == 1:
                raise OSError()
            return {"id": event.event_id}

    hook = Hook()
    custom = Ports(ports.storage_op, ports.run_store, hook)
    result = await Feed().collect(batch(), ports=custom)
    event = hook.events[0]
    assert result.status == "succeeded"
    assert ports.run_store.delivery(event.event_id)["state"] == "pending"
    assert await deliver(custom, event)
    assert hook.events == [event, event]
    assert not (tmp_path / "inbox").exists()


async def test_cancel_also_produces_event(ports):
    class Cancelled(Feed):
        async def fetch(self, request):
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await Cancelled().collect(batch(), ports=ports)
    assert ports.event_hook.list(1, True)[0]["event"]["metadata"]["status"] == "cancelled"


async def test_cancel_during_page_commit_preserves_the_saved_count(ports, monkeypatch):
    store = ports.run_store
    commit = store.commit_page
    entered = asyncio.Event()
    release = asyncio.Event()

    async def delayed(page, *, expected):
        entered.set()
        await release.wait()
        return await commit(page, expected=expected)

    monkeypatch.setattr(store, "commit_page", delayed)
    request = batch()
    download = asyncio.create_task(Feed().collect(request, ports=ports))
    await asyncio.wait_for(entered.wait(), 2)
    download.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await download
    result = store.result(request.run_id).metadata
    assert result.status == "cancelled"
    assert result.pages == len(store.manifest(request.run_id)) == 1
    assert result.created == 1
    assert not result.gaps


async def test_recover_interrupted_run_only_once(ports):
    store = ports.run_store
    request = batch()
    async with store.run(request):
        # Simulate an exit after starting a run but before committing any pages.
        store.recover()
        assert store.result(request.run_id) is None
    store.recover()
    store.recover()
    (event,) = await store.pending(limit=10)
    assert event.metadata.status == "failed"
    assert event.metadata.gaps == [(request.start, request.end)]
    assert event.metadata.error["code"] == "interrupted"
    assert await Feed().collect(request, ports=ports) == event.metadata


async def test_cleanup_requires_receipt_and_preserves_identity(ports, monkeypatch):
    feed = Feed()
    result = await feed.collect(batch(), ports=ports)
    store = ports.run_store
    (item,) = store.items(0, 1e12, 10)
    key = item.key.digest()
    monkeypatch.setattr(cleanup, "utcnow", lambda: item.saved_at + 3 * DAY)
    preview = CleanupRequest(retention_days=1)
    execute = CleanupRequest(retention_days=1, dry_run=False)
    assert (await feed.cleanup(execute, ports=ports)).skipped == [key]
    store.consume("collection.finished/" + result.run_id)
    assert (await feed.cleanup(preview, ports=ports)).candidates == [key]
    assert await ports.storage_op.verify(item)
    assert (await feed.cleanup(execute, ports=ports)).deleted == [key]
    assert not await ports.storage_op.verify(item)
    replay = await feed.collect(batch(), ports=ports)
    assert replay.created == 0
    assert replay.reused == 1
    assert not await ports.storage_op.verify(item)
    (store.root / "index.db").unlink()
    assert not store.items(0, 1e12, 10)


async def test_foreign_content_and_symlink(ports, tmp_path):
    run = await Feed().collect(batch(), ports=ports)
    store = ports.run_store
    (item,) = store.items(0, 1e12, 10)
    store.consume("collection.finished/" + run.run_id)
    path = ports.storage_op.body(item)
    path.write_text("modified")
    assert not await store.remove(item, ports.storage_op)
    assert path.read_text() == "modified"
    path.unlink()
    path.symlink_to(tmp_path / "unrelated")
    with pytest.raises(ValueError, match="symlink in storage"):
        await ports.storage_op.read(item)
    with pytest.raises(ValueError, match="invalid path segment"):
        LocalStorageOp(tmp_path, "..")


async def test_same_run_different_arguments_rejected(ports):
    from finance_mcp.data import Conflict

    feed = Feed()
    req = batch()
    await feed.collect(req, ports=ports)
    with pytest.raises(Conflict):
        await feed.collect(req.model_copy(update={"end": A + 2 * DAY}), ports=ports)
    assert len(feed.calls) == 1


async def test_no_advancing_past_hole_or_stalled_cursor(ports):
    class Incomplete(Feed):
        async def fetch(self, request):
            left, right = request.window
            if left == A:
                return Page(gaps=[request.window])
            return Page(complete_through=right)

    result = await Incomplete().collect(batch().model_copy(update={"end": A + DAY * 2}), ports=ports)
    assert result.status == "partial"
    assert result.gaps == [(A, A + DAY)]
    assert (await ports.run_store.load("default/incremental")).anchor == A
    await Feed().collect(batch(), ports=ports)
    assert (await ports.run_store.load("default/incremental")).anchor == A + DAY * 2

    class Stalled(Feed):
        async def fetch(self, request):
            return Page(has_more=True, next_token="same")

    stalled = await Stalled().collect(batch(stream="stalled"), ports=ports)
    assert stalled.pages == 1
    assert stalled.status == "failed"
    assert stalled.gaps


def test_recovery_preserves_marker_without_start_record(tmp_path):
    store = JournalRunStore(tmp_path, "news")
    marker = store.marker(store.unresolved, "orphan")
    marker.parent.mkdir(parents=True)
    marker.write_text("{}")
    with pytest.raises(ValueError, match="missing start record for run orphan"):
        store.recover()
    assert marker.exists()


async def test_outbox_only_contains_unacknowledged_events(ports):
    feed = Feed()
    await feed.collect(batch(), ports=ports)
    no_hook = Ports(ports.storage_op, ports.run_store)
    run = await feed.collect(batch(), ports=no_hook)
    (event,) = await ports.run_store.pending(limit=10)
    assert event.metadata.run_id == run.run_id
    assert await deliver(ports, event)
    assert not await ports.run_store.pending(limit=10)
