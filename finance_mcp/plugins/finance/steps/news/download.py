"""Schedule and persist news and release calendar updates."""

import asyncio
import sqlite3
from datetime import datetime, timedelta

from reme_app import FlowError, register

from finance_mcp.core.files import commit
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES
from finance_mcp.plugins.finance.schema import FixedBatch, NewsDownloadRequest

from .. import collection
from .base import NewsStep


@register("news_download_step")
class NewsDownloadStep(NewsStep):
    input_model = NewsDownloadRequest

    async def due(self, ctx, key, now):
        minutes = SOURCES[key]["interval_minutes"]
        if not minutes or now.minute % minutes == 0:
            return True
        if key != "nbs" or not self.has_source("nbs_calendar"):
            return False
        calendar = self.archive(ctx, "nbs_calendar")
        events = await asyncio.to_thread(calendar.query, scheduled_day=now.date(), limit=50)
        return any(
            abs(datetime.fromisoformat(row["scheduled_at"]) - now) <= timedelta(minutes=10)
            for row in events["items"]
        )

    async def collect(self, store, request: NewsDownloadRequest, now: datetime, *, scheduled: bool):
        provider = self.sources[store.source]
        slot = now.replace(second=0, microsecond=0) if scheduled else None
        async with store.claim():
            recent = None
            incremental = provider.supports_history and not request.explicit
            if scheduled or incremental:
                cursor = await asyncio.to_thread(store.resume, slot)
                if cursor is None:
                    return None
                if incremental:
                    recent = cursor
            batch = await provider.fetch(request.window(now, recent))
            return await commit(store.save, batch, manual_range=request.explicit)

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        now = collection.clock(ctx)
        stores = [self.archive(ctx, key) for key in dict.fromkeys(req.sources)]
        if req.explicit and any(not self.sources[store.source].supports_history for store in stores):
            raise FlowError("history_unavailable", "Rolling feeds only expose their current window")
        results = []
        for store in stores:
            result = {"source": store.source}
            try:
                if ctx.execution["phase"] == "scheduled" and not await self.due(ctx, store.source, now):
                    continue
                saved = await self.collect(store, req, now, scheduled=scheduled)
                if saved is None:
                    continue
                result.update(saved)
            except (ProviderError, OSError, ValueError, FlowError, sqlite3.Error) as exc:
                result.update(collection.failure(exc))
            results.append(result)
            await collection.record(ctx, store.root, now, result)
        return collection.finish(ctx, results)


@register("scheduled_news_download_step")
class ScheduledNewsDownloadStep(NewsDownloadStep):
    input_model = None
    settings_model = FixedBatch[NewsDownloadRequest]
