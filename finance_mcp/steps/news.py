"""Collection, schedules and read-only point-in-time queries for news feeds."""

import asyncio
import sqlite3
from datetime import date, datetime, time, timedelta

from flowllm import BaseStep, FlowError, register
from pydantic import AwareDatetime, Field, model_validator

from ..components.collection import SHANGHAI, clock, collecting, finish, observe
from ..components.news import Archive
from ..feeds import cls, news
from ..utils.date_range import DateRange
from ..utils.http import ProviderError


class NewsBatch(DateRange):
    sources: list[str] = Field(min_length=1)


class NewsQuery(DateRange):
    source: str
    consumer: str | None = Field(None, min_length=1, max_length=128)
    cursor: str | None = Field(None, pattern=r"^(?:[0-9]{8}:[0-9]{1,12})?$")
    as_of: AwareDatetime | None = None
    scheduled_day: date | None = None
    limit: int = Field(50, gt=0, le=2000, strict=True)

    @model_validator(mode="after")
    def check_mode(self):
        if self.scheduled_day and (self.days or self.start or not self.source.endswith("_calendar")):
            raise ValueError("Use scheduled_day for calendar sources only")
        if (self.consumer or self.cursor is not None) and (
            self.start
            or self.days
            or self.scheduled_day
            or self.as_of
            or (self.consumer and self.cursor is not None)
        ):
            raise ValueError("Choose a historical query, consumer, or cursor")
        return self


def allowed(ctx, key):
    return key in news.SOURCES and ctx.caller.allows(ctx.execution["job"], target=key)


def archive(ctx, key):
    if not allowed(ctx, key):
        raise FlowError("not_found")
    return Archive(ctx.app.paths.resource / "news", key)


@register("news_catalog")
class NewsCatalog(BaseStep):
    async def execute(self):
        ctx = self.context
        ctx.response.answer = {
            key: {
                "interval_minutes": minutes,
                "history": key == "cls",
                "type": "schedule" if minutes is None else "news",
                "time_precision": "day"
                if key in ("hkma", "fomc_calendar")
                else "minute"
                if minutes is None
                else "second",
                **await asyncio.to_thread(archive(ctx, key).status),
            }
            for key, (_, minutes) in news.SOURCES.items()
            if allowed(ctx, key)
        }


@register("news_read")
class NewsRead(BaseStep):
    input_model = NewsQuery

    async def execute(self):
        ctx = self.context
        ctx.response.answer = await asyncio.to_thread(archive(ctx, ctx.request.source).query, ctx.request)


@register("news_download")
class NewsDownload(BaseStep):
    input_model = NewsBatch
    sources = None

    async def due(self, key, now):
        minutes = news.SOURCES[key][1]
        if not minutes or now.minute % minutes == 0:
            return True
        if key != "nbs":
            return False
        calendar = archive(self.context, "nbs_calendar")
        events = await asyncio.to_thread(
            calendar.query, NewsQuery.model_validate({"source": "nbs_calendar", "scheduled_day": now.date()})
        )
        return any(
            abs(datetime.fromisoformat(row["scheduled_at"]) - now) <= timedelta(minutes=10)
            for row in events["items"]
        )

    async def download(self, store, req, now):
        if store.source != "cls":
            return await news.download(store.source)
        if req.start:
            return await cls.download(
                datetime.combine(req.start, time.min, SHANGHAI),
                min(now, datetime.combine(req.end, time.min, SHANGHAI)),
            )
        if req.days:
            start = now.date() - timedelta(days=req.days - 1)
            return await cls.download(datetime.combine(start, time.min, SHANGHAI), now)
        return await cls.download(end=now, recent=await asyncio.to_thread(store.recent))

    async def execute(self):
        ctx = self.context
        req = NewsBatch(sources=self.sources) if self.sources else ctx.request
        now = clock(ctx)
        stores = [archive(ctx, key) for key in dict.fromkeys(req.sources)]
        explicit = bool(req.start or req.days)
        if explicit and any(store.source != "cls" for store in stores):
            raise FlowError("history_unavailable", "Rolling feeds only expose their current window")
        results = []
        for store in stores:
            result = {"source": store.source}
            try:
                if ctx.execution["phase"] == "scheduled" and not await self.due(store.source, now):
                    continue
                async with collecting(store.state):
                    last = await asyncio.to_thread(store.last_poll) if self.sources else None
                    if (
                        self.sources
                        and last
                        and datetime.fromisoformat(last) >= now.replace(second=0, microsecond=0)
                    ):
                        continue
                    batch = await self.download(store, req, now)
                    result.update(await asyncio.to_thread(store.save, batch, manual_range=explicit))
            except (ProviderError, OSError, ValueError, FlowError, sqlite3.Error) as exc:
                result.update(
                    error=getattr(exc, "code", "storage_error"), retryable=getattr(exc, "retryable", False)
                )
            results.append(result)
            await asyncio.to_thread(observe, store.root, ctx.execution["job"], now, result)
        finish(ctx, results)
