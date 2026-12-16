"""Collect versioned resources and commit a cursor only after the whole page is safe."""

import asyncio
import json
import logging
import re
from abc import ABC, abstractmethod
from datetime import timedelta
from typing import Any, final

from flowllm import BaseComponent

from .cleanup import clean
from .delivery import finish
from .identity import content_revision
from .models import (
    Checkpoint,
    CleanupRequest,
    CollectRequest,
    FetchRequest,
    Page,
    PageCommit,
    RunEvent,
    RunMetadata,
    utcnow,
)
from .ports import EventHook, RunSchema, RunStore, StorageOp, summarize_run

log = logging.getLogger(__name__)


class Conflict(Exception):
    """A run key or checkpoint no longer matches the submitted request."""


def _digest(cursor):
    return content_revision(json.dumps(cursor, sort_keys=True, separators=(",", ":")))


class BaseConnector(BaseComponent, ABC):
    component_type = "connector"
    stream = "default"
    request_model: type[CollectRequest] = CollectRequest
    event_model: type[RunEvent] = RunEvent

    def __init__(
        self,
        *,
        storage_op,
        run_store,
        event_hook=None,
        retention_days=None,
        cleanup_interval=None,
        cleanup_every=None,
        cleanup_dry_run=True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        if not storage_op or not run_store:
            raise ValueError("storage_op and run_store are required")
        self.storage_op = self._dependency(storage_op, StorageOp)
        self.run_store = self._dependency(run_store, RunStore)
        self.event_hook = self._dependency(event_hook, EventHook) if event_hook is not None else None
        if cleanup_every is not None and cleanup_interval is not None:
            raise ValueError("choose cleanup_interval or cleanup_every")
        for value in (cleanup_every, retention_days):
            if value is not None and (type(value) is not int or value <= 0):
                raise ValueError("expected positive integer")
        duration = timedelta(days=1) if cleanup_interval is None else cleanup_interval
        if isinstance(duration, str) and (match := re.fullmatch(r"([1-9]\d*)([smhd])", duration)):
            duration = timedelta(seconds=int(match[1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[match[2]])
        if not isinstance(duration, timedelta) or duration <= timedelta(0):
            raise ValueError("invalid cleanup interval")
        if type(cleanup_dry_run) is not bool:
            raise ValueError("cleanup_dry_run must be boolean")
        self.retention_days = retention_days
        self.cleanup_every = cleanup_every
        self.cleanup_interval = duration.total_seconds()
        self.cleanup_dry_run = cleanup_dry_run

    def _dependency(self, value, component):
        if isinstance(value, component):
            return value
        if not isinstance(value, str) or not value:
            raise ValueError(f"invalid {component.component_type}")
        return self.bind(value, component, optional=False)

    def open_store(self, scope):
        schema = RunSchema(self.request_model, self.event_model, self.summarize, self.event_hook is not None)
        return self.run_store.open(self.name, scope, schema)

    @abstractmethod
    async def fetch(self, request: FetchRequest, *args: Any, **kwargs: Any) -> Page | None:
        """Return one page, or None when no checkpoint needs to change."""

    def retention_for(self, item):
        return item.replayable

    def summarize(self, request, initial, progress, **fields):
        return summarize_run(request, initial, progress, **fields)

    @final
    async def cleanup(self, request: CleanupRequest, *, scope):
        if request.retention_days not in (None, self.retention_days):
            raise ValueError("retention is configured on the connector")
        request = request.model_copy(update={"retention_days": self.retention_days})
        store = self.open_store(scope)
        return await clean(request, store, self.storage_op.open(self.name, scope))

    async def _scheduled_cleanup(self, request, store, scope):
        if not self.retention_days or request.phase != "scheduled":
            return
        try:
            async with asyncio.timeout(min(5, request.deadline_seconds / 4)):
                if await store.claim_cleanup(
                    request.trigger_id or request.run_id, self.cleanup_every, self.cleanup_interval
                ):
                    result = await self.cleanup(CleanupRequest(dry_run=self.cleanup_dry_run), scope=scope)
                    log.info(
                        "cleanup %s candidates=%d deleted=%d failed=%d",
                        self.name,
                        len(result.candidates),
                        len(result.deleted),
                        len(result.failed),
                    )
        except Exception:
            log.exception("cleanup failed for %s", self.name)

    @final
    async def collect(self, request: CollectRequest, *, scope, **fetch_options) -> RunMetadata:
        """Keep fetch options local to this run. Only the request goes into the journal."""
        if not isinstance(request, self.request_model):
            raise ValueError("invalid request type")
        if request.connector != self.name:
            raise ValueError("wrong connector")
        store = self.open_store(scope)
        storage = self.storage_op.open(self.name, scope)
        async with store.run(request) as previous:
            if previous is not None:
                return previous
            return await self._download(request, store, storage, scope, fetch_options)

    async def _save(self, storage, items, remaining):
        refs = {}
        for item in items:
            if item.key.connector != self.name:
                raise ValueError("foreign resource")
            replayable = self.retention_for(item)
            saved = await storage.put_if_absent(item.model_copy(update={"replayable": replayable}))
            remaining -= saved.size
            if saved.key != item.key or remaining < 0:
                raise ValueError("invalid resource or byte limit exceeded")
            refs[item.key.digest()] = saved
        return list(refs.values()), remaining

    async def _download(self, request, store, storage, scope, fetch_options):
        started = utcnow()
        stream = request.stream + "/" + request.mode
        progress = []
        created = reused = 0
        remaining = request.max_bytes
        error = initial = None
        cancelled = more = False
        try:
            async with asyncio.timeout(request.deadline_seconds):
                await self._scheduled_cleanup(request, store, scope)
                state = await store.load(stream)
                initial = state.cursor
                seen = {_digest(initial)}
                conflicts = 0
                while len(progress) < request.page_limit:
                    fetch = FetchRequest(collect=request, cursor=state.cursor, limit=request.page_size)
                    page = await self.fetch(fetch, **fetch_options)
                    if page is None:
                        more = False
                        break
                    cursor = page.next_cursor if page.next_cursor is not None else state.cursor
                    digest = _digest(cursor)
                    if page.has_more and digest in seen:
                        raise ValueError("cursor_stalled")
                    refs, remaining = await self._save(storage, page.items, remaining)
                    record = PageCommit(
                        run_id=request.run_id,
                        stream=stream,
                        refs=refs,
                        checkpoint=Checkpoint(generation=state.generation + 1, cursor=cursor),
                        has_more=page.has_more,
                        progress=page.progress,
                    )
                    # A commit already in flight may finish even if its caller is cancelled.
                    write = asyncio.create_task(store.commit_page(record, expected=state.generation))
                    try:
                        commit = await asyncio.shield(write)
                    except asyncio.CancelledError:
                        commit = await write
                        cancelled = True
                    except Conflict:
                        conflicts += 1
                        if conflicts >= 3:
                            raise
                        state = await store.load(stream)
                        seen = {_digest(state.cursor)}
                        continue
                    seen.add(digest)
                    state = commit.checkpoint
                    progress.append(commit.progress)
                    created += len(commit.changes)
                    reused += len(refs) - len(commit.changes)
                    more = page.has_more
                    page.committed()
                    if cancelled:
                        raise asyncio.CancelledError
                    if not more:
                        break
        except asyncio.CancelledError:
            cancelled = True
        except Exception as exc:
            error = {
                "code": getattr(exc, "code", type(exc).__name__),
                "retryable": getattr(exc, "retryable", not isinstance(exc, ValueError)),
            }
            log.warning("collection %s failed: %s", request.run_id, error["code"])
        status = "succeeded" if created else "unchanged"
        if error:
            status = "partial" if progress else "failed"
        result = self.summarize(
            request,
            initial,
            progress,
            run_id=request.run_id,
            connector=self.name,
            mode=request.mode,
            phase=request.phase,
            status="cancelled" if cancelled else status,
            started_at=started,
            pages=len(progress),
            created=created,
            reused=reused,
            has_more=more,
            manifest=f"runs/{request.run_id}/pages",
            error=error,
        )
        await finish(store, self.event_hook, result, self.event_model)
        if cancelled:
            raise asyncio.CancelledError
        return result
