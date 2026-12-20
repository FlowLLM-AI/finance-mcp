"""Discover authorized datasets and read local partitions."""

import asyncio
import json

from flowllm import BaseStep, FlowError, register

from ...components.tushare.api import CATALOG
from ...components.tushare.store import source
from .base import MarketStep, Query, Selection


@register("tushare_catalog")
class Catalog(BaseStep):
    async def execute(self):
        ctx = self.context
        ctx.response.answer = {
            k: v for k, v in CATALOG.items() if ctx.caller.allows(ctx.execution["job"], target=k)
        }


@register("tushare_coverage")
class Coverage(MarketStep):
    input_model = Selection

    async def execute(self):
        req = self.context.request
        self.check(source(req.dataset))
        store = self.tushare.store
        info = store.info(req.dataset, req.partition)
        ok = False
        if info:
            try:
                await asyncio.to_thread(store.resolve, req.dataset, req.partition, info["revision"])
                ok = info.get("status") != "conflicted"
            except ValueError:
                pass
        self.context.response.answer = {"complete": ok, "partition": info}


@register("tushare_read")
class Read(MarketStep):
    input_model = Query

    async def execute(self):
        req = self.context.request
        self.check(source(req.dataset))
        store = self.tushare.store
        info = store.info(req.dataset, req.partition)
        if not info:
            raise FlowError("not_found")

        if info.get("status") == "conflicted" and not req.allow_conflicts:
            raise FlowError("invalid_request", "Conflicting records. Use allow_conflicts=true for raw rows.")

        def load():
            import polars as pl

            with store.pinned_path(req.dataset, req.partition, info["revision"]) as path:
                query = pl.scan_parquet(path).slice(req.offset, req.limit)
                if req.columns:
                    query = query.select(req.columns)
                return json.loads(query.collect().write_json())

        self.context.response.answer = {"partition": info, "rows": await asyncio.to_thread(load)}
