"""Convert one provider window into a resumable connector page."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from flowllm import register

from .base import BaseConnector
from .checkpoint import advance, clipped, coalesce, gaps
from .journal import LocalJournal
from .models import FetchRequest, Page, utcnow
from .ports import RunStore, StorageOp
from .windows import (
    TimeWindowRequest,
    WindowCursor,
    WindowEvent,
    WindowFetchRequest,
    WindowPage,
    WindowProgress,
    WindowResult,
    iter_windows,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")


def parse_date(value):
    t = datetime.fromisoformat(value)
    if not t.tzinfo:
        t = t.replace(tzinfo=SHANGHAI)
    return t.astimezone(SHANGHAI)


@register("time_window")
class TimeWindowConnector(BaseConnector):
    """Plan and commit windows for any Step without retaining its client or credentials."""

    request_model = TimeWindowRequest
    event_model = WindowEvent
    window_size = timedelta(days=1)

    def __init__(
        self, *, storage_op: str | StorageOp = "local", run_store: str | RunStore = "local", **kwargs
    ):
        super().__init__(storage_op=storage_op, run_store=run_store, **kwargs)

    def open_store(self, scope) -> LocalJournal:
        store = super().open_store(scope)
        if not isinstance(store, LocalJournal):
            raise TypeError("time_window requires the local journal")
        return store

    async def _start(self):
        await asyncio.to_thread(self.open_store(None).recover)

    async def position(self, stream, mode, *, scope):
        checkpoint = await self.open_store(scope).load(f"{stream}/{mode}")
        return WindowCursor.model_validate(checkpoint.cursor or {})

    def retention_for(self, item):
        return self.settings.get("replayable") is True or item.replayable

    async def history_window(self, stream, end, *, scope):
        start = end - timedelta(days=self.settings.get("history_days", 1))
        history = await self.position(stream, "backfill", scope=scope)
        live = await self.position(stream, "incremental", scope=scope)
        missing = gaps((start, end), [*history.covered, *live.covered])
        if not missing:
            return None
        # A rolling horizon must not invalidate a token for an unfinished page.
        if history.page_token and history.window:
            first, last = history.window
            if last <= end and any(first < right and left < last for left, right in missing):
                return history.window
        left, right = missing[-1]
        batch = timedelta(days=self.settings.get("history_batch_days", 7))
        return max(left, right - batch), right

    async def prepare(self, *, run_id, owner, signature, scope, **options) -> TimeWindowRequest | None:
        """Reserve the original window, even when a retry arrives on a later day."""
        store = self.open_store(scope)
        request = await asyncio.to_thread(store.reserved, run_id, owner, signature)
        if request is None:
            plan = await self.build_request(run_id=run_id, scope=scope, **options)
            if plan is None:
                return None
            request = await asyncio.to_thread(store.reserve, plan, owner, signature)
        return TimeWindowRequest.model_validate(request)

    async def build_request(
        self,
        *,
        run_id,
        stream,
        phase,
        mode,
        boundary,
        scope,
        previous=None,
        start=None,
        end=None,
        days=None,
        rescan=False,
        **limits,
    ):
        latest = boundary(utcnow() - timedelta(minutes=self.settings.get("delay_minutes", 0)))
        if mode == "incremental":
            if start or end or days or rescan:
                raise ValueError("incremental uses checkpoint")
            state = await self.position(stream, mode, scope=scope)
            # The provider's continuation token belongs to the original time window.
            if state.target and state.next_start:
                start, end = state.target
            else:
                end = latest
                overlap = timedelta(minutes=self.settings.get("overlap_minutes", 120))
                start = boundary(state.anchor - overlap) if state.anchor else end - self.window_size
        elif phase != "manual":
            window = await self.history_window(stream, previous or latest, scope=scope)
            if not window:
                return None
            start, end = window
        elif days and not (start or end):
            start, end = latest - timedelta(days=days), latest
        elif start and end and not days:
            start, end = parse_date(start), parse_date(end)
            if (start, end) != (boundary(start), boundary(end)):
                raise ValueError("unaligned interval")
        else:
            raise ValueError("specify days or start/end")
        return TimeWindowRequest(
            run_id=run_id,
            connector=self.name,
            mode=mode,
            phase=phase,
            start=start,
            end=end,
            stream=stream,
            rescan=rescan,
            **limits,
        )

    def plan(self, request, cursor):
        known = cursor.covered if request.mode == "backfill" and not request.rescan else []
        start = request.start
        if cursor.target == (start, request.end) and cursor.next_start:
            start = cursor.next_start
        for a, b in gaps((start, request.end), known):
            yield from iter_windows(a, b, self.window_size)

    async def fetch(
        self, request: FetchRequest, *, fetch_window: Callable[[WindowFetchRequest], Awaitable[WindowPage]]
    ) -> Page | None:
        collect = request.collect
        if not isinstance(collect, TimeWindowRequest):
            raise ValueError("expected a time window request")
        state = WindowCursor.model_validate(request.cursor or {})
        windows = self.plan(collect, state)
        window = next(windows, None)
        if window is None:
            return None
        token = state.page_token if state.window == window else None
        page = await fetch_window(
            WindowFetchRequest(window=window, anchor=state.anchor, page_token=token, limit=request.limit)
        )
        end = page.complete_through
        if end and not window[0] <= end <= window[1]:
            raise ValueError("invalid coverage")
        if page.has_more:
            if not page.next_token or page.next_token == token:
                raise ValueError("cursor_stalled")
            following = window
            progress = WindowProgress()
        else:
            following = next(windows, None)
            covered = gaps((window[0], end), page.gaps) if end else []
            progress = WindowProgress(covered=covered, checked=window)
        target = collect.start, collect.end
        next_token = page.next_token if page.has_more else None
        cursor = advance(state, progress.covered, window, next_token, target=target, following=following)
        return Page(
            items=page.items,
            next_cursor=cursor.model_dump(mode="json"),
            has_more=following is not None,
            progress=progress.model_dump(mode="json"),
        )

    def summarize(self, request, initial, progress, **fields):
        target = request.start, request.end
        covered = []
        state = WindowCursor.model_validate(initial or {})
        if request.mode == "backfill" and not request.rescan:
            covered = clipped(target, state.covered)
        elif state.target == target and state.next_start:
            covered = clipped((request.start, state.next_start), state.covered)
        pages = [WindowProgress.model_validate(p) for p in progress]
        covered = coalesce(covered + [w for page in pages for w in page.covered])
        if fields["has_more"] and not fields["error"]:
            missing = [gap for page in pages if page.checked for gap in gaps(page.checked, covered)]
        else:
            missing = gaps(target, covered)
        if fields["status"] != "cancelled" and (fields["error"] or missing):
            fields["status"] = "partial" if covered or fields["created"] else "failed"
        return WindowResult(**fields, requested=target, covered=covered, gaps=missing)
