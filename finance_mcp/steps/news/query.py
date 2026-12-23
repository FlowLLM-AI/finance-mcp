"""Discover authorized sources and read archived news."""

import asyncio

from flowllm import BaseStep, register

from ...components.news.catalog import SOURCES
from .base import NewsQuery, allowed, archive


@register("news_catalog")
class NewsCatalog(BaseStep):
    supports_targets = True

    async def execute(self, ctx):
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
class NewsRead(BaseStep):
    supports_targets = True
    input_model = NewsQuery

    async def execute(self, ctx):
        ctx.response.answer = await asyncio.to_thread(archive(ctx, ctx.request.source).query, ctx.request)
