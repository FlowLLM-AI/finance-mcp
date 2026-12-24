"""Discover authorized sources and read archived news."""

import asyncio

from flowllm import register

from ...components.news.catalog import SOURCES
from ..shared.collection import DataStep
from .base import NewsQuery, allowed, archive


@register("news_catalog")
class NewsCatalog(DataStep):
    async def run(self, ctx):
        ctx.response.answer = {
            key: {
                "interval_minutes": spec["interval_minutes"],
                "history": spec["history"],
                "type": "schedule" if spec["interval_minutes"] is None else "news",
                "time_precision": spec["time_precision"],
                **await asyncio.to_thread(archive(ctx, key).status),
            }
            for key, spec in SOURCES.items()
            if allowed(ctx, key)
        }


@register("news_read")
class NewsRead(DataStep):
    input_model = NewsQuery

    async def run(self, ctx):
        ctx.response.answer = await asyncio.to_thread(archive(ctx, ctx.request.source).query, ctx.request)
