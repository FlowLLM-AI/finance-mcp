"""Schedule and persist news and release calendar updates."""

import asyncio
import sqlite3
from datetime import datetime, time, timedelta

from pydantic import Field
from reme.app import FlowError, register

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import collecting, commit
from finance_mcp.core.http import ProviderError
from finance_mcp.core.steps import collection
from finance_mcp.core.steps.date_range import DateRange

from ..components.base import NewsWindow
from ..resources.catalog import SOURCES
from .base import NewsQuery, NewsStep


class NewsBatch(DateRange):
    sources: list[str] = Field(min_length=1)


@register("news_download")
class NewsDownload(NewsStep):
    input_model = NewsBatch

    async def due(self, ctx, key, now):
        minutes = SOURCES[key]["interval_minutes"]
        if not minutes or now.minute % minutes == 0:
            return True
        if key != "nbs" or not self.has_source("nbs_calendar"):
            return False
        calendar = self.archive(ctx, "nbs_calendar")
        events = await asyncio.to_thread(
            calendar.query, NewsQuery.model_validate({"source": "nbs_calendar", "scheduled_day": now.date()})
        )
        return any(
            abs(datetime.fromisoformat(row["scheduled_at"]) - now) <= timedelta(minutes=10)
            for row in events["items"]
        )

    async def download(self, provider, store, req, now):
        start, end, recent = None, now, None
        if req.start:
            start = datetime.combine(req.start, time.min, SHANGHAI)
            end = min(now, datetime.combine(req.end, time.min, SHANGHAI))
        elif req.days:
            day = now.date() - timedelta(days=req.days - 1)
            start = datetime.combine(day, time.min, SHANGHAI)
        elif provider.supports_history:
            recent = await asyncio.to_thread(store.recent)
        return await provider.fetch(NewsWindow(start, end, recent))

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        now = collection.clock(ctx)
        stores = [self.archive(ctx, key) for key in dict.fromkeys(req.sources)]
        explicit = bool(req.start or req.days)
        if explicit and any(not self.sources[store.source].supports_history for store in stores):
            raise FlowError("history_unavailable", "Rolling feeds only expose their current window")
        results = []
        for store in stores:
            result = {"source": store.source}
            try:
                if ctx.execution["phase"] == "scheduled" and not await self.due(ctx, store.source, now):
                    continue
                async with collecting(store.state):
                    last = await asyncio.to_thread(store.last_poll) if scheduled else None
                    if (
                        scheduled
                        and last
                        and datetime.fromisoformat(last) >= now.replace(second=0, microsecond=0)
                    ):
                        continue
                    batch = await self.download(self.sources[store.source], store, req, now)
                    result.update(await commit(store.save, batch, manual_range=explicit))
            except (ProviderError, OSError, ValueError, FlowError, sqlite3.Error) as exc:
                result.update(collection.failure(exc))
            results.append(result)
            await asyncio.to_thread(collection.observe, store.root, ctx.execution["job"], now, result)
        return collection.finish(ctx, results)


@register("scheduled_news_download")
class ScheduledNewsDownload(NewsDownload):
    input_model = None
    settings_model = collection.FixedBatch[NewsBatch]
