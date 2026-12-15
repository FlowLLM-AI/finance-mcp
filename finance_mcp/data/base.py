import asyncio
from abc import ABC, abstractmethod
from datetime import timedelta
from typing import final

from .checkpoint import advance, clipped, coalesce, gaps
from .cleanup import clean
from .delivery import finish
from .models import CollectRequest, FetchRequest, Page, PageCommit, RunMetadata, utcnow
from .ports import Ports
from .windows import iter_windows


class Conflict(Exception):
    """A run key or checkpoint no longer matches the submitted request."""


class BaseDataConnector(ABC):
    window_size = timedelta(days=1)
    replayable = False

    @abstractmethod
    async def fetch(self, request: FetchRequest) -> Page: ...

    def plan(self, request, state):
        known = state.covered if request.mode == "backfill" and not request.rescan else []
        for a, b in gaps((request.start, request.end), known):
            yield from iter_windows(a, b, self.window_size)

    def retention_for(self, item):
        return self.replayable or item.replayable

    @final
    async def cleanup(self, request, *, ports):
        return await clean(request, ports)

    @final
    async def collect(self, request: CollectRequest, *, ports: Ports):
        async with ports.run_store.run(request) as previous:
            if previous:
                return previous
            return await self._download(request, ports)

    async def _download(self, request, ports):
        store = ports.run_store
        started = utcnow()
        target = request.start, request.end
        stream = request.stream + "/" + request.mode
        covered = []
        created = reused = pages = size = attempts = 0
        error = None
        cancelled = False
        try:
            async with asyncio.timeout(request.deadline_seconds):
                state = await store.load(stream)
                if request.mode == "backfill" and not request.rescan:
                    covered = clipped(target, state.covered)
                for window in self.plan(request, state):
                    seen = set()
                    while True:
                        attempts += 1
                        if attempts > request.page_limit:
                            raise ValueError("page_limit")
                        state = await store.load(stream)
                        token = state.page_token if state.window == window else None
                        page = await self.fetch(
                            FetchRequest(
                                window=window, anchor=state.anchor, page_token=token, limit=request.page_size
                            )
                        )
                        if page.has_more and (
                            not page.next_token or page.next_token == token or page.next_token in seen
                        ):
                            raise ValueError("cursor_stalled")
                        complete = page.complete_through
                        if complete and not window[0] <= complete <= window[1]:
                            raise ValueError("invalid coverage")
                        part = (
                            gaps((window[0], complete), page.gaps) if complete and not page.has_more else []
                        )
                        refs = {}
                        for item in page.items:
                            if item.key.connector != request.connector:
                                raise ValueError("wrong connector")
                            replayable = self.retention_for(item)
                            if replayable != item.replayable:
                                item = item.model_copy(update={"replayable": replayable})
                            saved = await ports.storage_op.put_if_absent(item)
                            size += saved.size
                            if size > request.max_bytes:
                                raise ValueError("byte_limit")
                            refs[item.key.digest()] = saved
                        next_token = page.next_token if page.has_more else None
                        record = PageCommit(
                            run_id=request.run_id,
                            stream=stream,
                            refs=list(refs.values()),
                            covered=part,
                            checkpoint=advance(state, part, window, next_token),
                        )
                        # A file commit already running on a thread cannot be cancelled.
                        # Account for it before closing this run, even on a timeout.
                        write = asyncio.create_task(store.commit_page(record, expected=state.generation))
                        interrupted = False
                        try:
                            commit = await asyncio.shield(write)
                        except asyncio.CancelledError:
                            interrupted = True
                            commit = await write
                        except Conflict:
                            continue
                        pages += 1
                        created += len(commit.changes)
                        reused += len(refs) - len(commit.changes)
                        covered = coalesce([*covered, *part])
                        if interrupted:
                            raise asyncio.CancelledError
                        if not page.has_more:
                            break
                        seen.add(next_token)
        except asyncio.CancelledError:
            cancelled = True
        except Exception as exc:
            error = {
                "code": getattr(exc, "code", type(exc).__name__),
                "retryable": not isinstance(exc, ValueError),
            }
            if ports.logger:
                ports.logger.warning("collection %s failed %s", request.run_id, error["code"])
        missing = gaps(target, covered)
        if cancelled:
            status = "cancelled"
        elif error or missing:
            status = "partial" if covered or created else "failed"
        else:
            status = "succeeded" if created else "unchanged"
        result = RunMetadata(
            run_id=request.run_id,
            connector=request.connector,
            mode=request.mode,
            phase=request.phase,
            status=status,
            started_at=started,
            requested=target,
            covered=covered,
            gaps=missing,
            pages=pages,
            created=created,
            reused=reused,
            manifest=f"runs/{request.run_id}/pages",
            error=error,
        )
        await finish(ports, result)
        if cancelled:
            raise asyncio.CancelledError()
        return result
