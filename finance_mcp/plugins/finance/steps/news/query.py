"""Discover configured feeds and query the same archive by publication or receipt."""

import asyncio

from reme_app import JobContext, register

from finance_mcp.core.dates import DAY, SHANGHAI
from finance_mcp.core.files import commit
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES
from finance_mcp.plugins.finance.schema import NewsByConsumer, NewsByCursor, NewsReadRequest

from .. import collection
from .base import NewsStep


@register("news_catalog_step")
class NewsCatalogStep(NewsStep):
    async def run(self, ctx):
        result = {}
        for key in self.sources:
            spec = SOURCES[key]
            result[key] = {
                "interval_minutes": spec["interval_minutes"],
                "history": spec["history"],
                "type": "schedule" if spec["interval_minutes"] is None else "news",
                "time_precision": spec["time_precision"],
                **await asyncio.to_thread(self.archive(ctx, key).status),
            }
        return result


@register("news_read_step")
class NewsReadStep(NewsStep):
    input_model = NewsReadRequest

    async def run(self, ctx: JobContext[NewsReadRequest]):
        req = ctx.request
        archive = self.archive(ctx, req.source)
        start, end = req.start, req.end
        if req.days:
            today = (req.as_of or collection.clock(ctx)).astimezone(SHANGHAI).date()
            end = today + DAY
            start = end - req.days * DAY
        return await asyncio.to_thread(
            archive.query,
            limit=req.limit,
            as_of=req.as_of,
            start=start,
            end=end,
            scheduled_day=req.scheduled_day,
        )


@register("news_read_changes_step")
class NewsReadChangesStep(NewsStep):
    input_model = NewsByCursor | NewsByConsumer

    async def run(self, ctx: JobContext[NewsByCursor | NewsByConsumer]):
        req = ctx.request
        archive = self.archive(ctx, req.source)
        if isinstance(req, NewsByCursor):
            return await asyncio.to_thread(archive.changes, limit=req.limit, cursor=req.cursor)
        return await commit(archive.changes, limit=req.limit, consumer=req.consumer)
