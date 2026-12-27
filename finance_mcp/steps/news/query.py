"""Discover configured feeds and query the same archive by publication or receipt."""

import asyncio

from reme.app import register

from ...components.news.catalog import SOURCES
from .base import ByConsumer, ByCursor, NewsQuery, NewsStep


@register("news_catalog")
class NewsCatalog(NewsStep):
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


@register("news_read")
class NewsRead(NewsStep):
    input_model = NewsQuery

    async def run(self, ctx):
        return await asyncio.to_thread(self.archive(ctx, ctx.request.source).query, ctx.request)


@register("news_read_changes")
class NewsReadChanges(NewsStep):
    input_model = ByCursor | ByConsumer

    async def run(self, ctx):
        req = ctx.request
        archive = self.archive(ctx, req.source)
        if isinstance(req, ByCursor):
            return await asyncio.to_thread(archive.changes, limit=req.limit, cursor=req.cursor)
        return await asyncio.to_thread(archive.changes, limit=req.limit, consumer=req.consumer)
