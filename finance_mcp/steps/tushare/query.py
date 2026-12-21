"""Discover authorized datasets and read local partitions."""

import asyncio
import json

from flowllm import BaseStep, FlowError, register

from ...components.tushare.api import API_REGISTRY, CATALOG
from ...components.tushare.live import live_view
from ...components.tushare.store import source
from ...components.tushare.views import AUCTIONS, classified, unambiguous
from .base import MarketStep, Query, Selection
from .minutes import minute_coverage
from .realtime import SLOTS


@register("tushare_catalog")
class Catalog(BaseStep):
    async def execute(self):
        ctx = self.context
        ctx.response.answer = {
            k: v for k, v in CATALOG.items() if ctx.caller.allows(ctx.execution["job"], target=k)
        }


class PartitionStep(MarketStep):
    async def partition(self):
        req = self.context.request
        api = source(req.dataset)
        self.check(api)
        store = self.tushare.store
        if req.view == "raw":
            return store.info(req.dataset, req.partition), None
        if req.view == "unambiguous":
            spec = API_REGISTRY.get(api)
            if not spec or spec.mode != "daily" or not spec.sort_fields:
                raise FlowError("invalid_request", "Use a daily dataset with declared keys")
            return await asyncio.to_thread(
                unambiguous, store, req.dataset, req.partition, list(spec.sort_fields)
            )
        if len(req.partition) != 8 or not req.partition.isdigit():
            raise FlowError("invalid_request", "Expected a YYYYMMDD partition")
        if req.view == "classified":
            if api not in AUCTIONS:
                raise FlowError("invalid_request", "Use stk_auction or etf_auction")
            for name in (*AUCTIONS, *AUCTIONS.values()):
                self.check(name)
            return await asyncio.to_thread(classified, store, api, req.partition)
        slot = req.dataset.rsplit("_", 1)[-1]
        if api not in {"rt_min", "rt_etf_min"} or slot not in SLOTS:
            raise FlowError("invalid_request", "Use a scheduled minute such as rt_min_0930")
        self.check(api + "_daily")
        traded = req.view == "traded"
        slots = SLOTS[: SLOTS.index(slot) + 1] if traded else [slot]
        return await asyncio.to_thread(live_view, store, api, req.partition, slots, traded=traded)


@register("tushare_coverage")
class Coverage(PartitionStep):
    input_model = Selection

    async def execute(self):
        req = self.context.request
        store = self.tushare.store
        ok = False
        info = None
        try:
            info, rows = await self.partition()
            if info and rows is None:
                spec = API_REGISTRY.get(source(req.dataset))
                # Parameterized single-symbol queries have a hashed partition
                # and must not be compared with the full market.
                if spec and spec.mode == "mins" and len(req.partition) == 8 and req.partition.isdigit():
                    self.check("daily" if spec.market == "a_stock" else "fund_daily")
                    if spec.market == "a_etf":
                        self.check("etf_basic")
                    info = await asyncio.to_thread(
                        minute_coverage, store, spec.market, req.dataset, req.partition, info
                    )
                else:
                    await asyncio.to_thread(store.resolve, req.dataset, req.partition, info["revision"])
            ok = bool(
                info
                and info.get("status") != "conflicted"
                and not info.get("excluded_rows")
                and info.get("expected") != 0
                and info.get("missing", []) == []
                and not info.get("unexpected")
            )
        except (ValueError, FileNotFoundError):
            pass
        self.context.response.answer = {"complete": ok, "partition": info}


@register("tushare_read")
class Read(PartitionStep):
    input_model = Query

    async def execute(self):
        req = self.context.request
        store = self.tushare.store
        info, rows = await self.partition()
        if not info:
            raise FlowError("not_found")

        if rows is None and info.get("status") == "conflicted" and not req.allow_conflicts:
            raise FlowError("invalid_request", "Conflicting records. Use allow_conflicts=true for raw rows.")

        def page(query):
            query = query.slice(req.offset, req.limit)
            if req.columns:
                query = query.select(req.columns)
            return json.loads(query.collect().write_json())

        def load():
            import polars as pl

            if rows is not None:
                return page(rows.lazy())
            with store.pinned_path(req.dataset, req.partition, info["revision"]) as path:
                return page(pl.scan_parquet(path))

        self.context.response.answer = {"partition": info, "rows": await asyncio.to_thread(load)}
