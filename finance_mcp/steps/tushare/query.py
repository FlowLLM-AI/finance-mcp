"""Discover authorized datasets and read local partitions."""

import asyncio
import json

from flowllm import BaseStep, FlowError, register

from ...components.tushare.aliases import TAIL_DAY
from ...components.tushare.api import API_REGISTRY, CATALOG
from ...components.tushare.live import live_view
from ...components.tushare.quality import PREMARKET_INPUTS, inspect_partition, supports_quality
from ...components.tushare.store import source
from ...components.tushare.views import AUCTIONS, US_TABLES, classified, consensus, unambiguous
from .base import MarketStep, Query, Selection
from .funds import fund_close
from .minutes import minute_coverage
from .realtime import SLOTS


@register("tushare_catalog")
class Catalog(BaseStep):
    supports_targets = True

    async def execute(self, ctx):
        ctx.response.answer = {
            k: v for k, v in CATALOG.items() if ctx.caller.allows(ctx.execution["job"], target=k)
        }


class PartitionStep(MarketStep):
    async def partition(self, ctx, *, coverage=False):
        req = ctx.request
        api = source(req.dataset)
        self.check(ctx, api)
        store = self.tushare.store
        if req.view == "quality" and api == "fund_daily" and req.partition == TAIL_DAY:
            self.check(ctx, "etf_mins")
            self.check(ctx, "etf_mins_1min")
            return await asyncio.to_thread(fund_close, store, req.reference_as_of)
        supported = supports_quality(req.dataset, req.partition)
        if req.reference_as_of is not None and (req.view != "quality" or api != "stk_premarket"):
            raise FlowError(
                "invalid_request",
                "Use reference_as_of with the stk_premarket or reviewed fund_daily quality view",
            )
        if req.view == "quality" and not supported:
            raise FlowError("invalid_request", "No quality view for this partition")
        if req.view == "consensus":
            if req.dataset not in US_TABLES or len(req.partition) != 8 or not req.partition.isdigit():
                raise FlowError("invalid_request", "Use a US daily quote partition with declared keys")
            keys = list(API_REGISTRY[req.dataset].sort_fields)
            info, rows = await asyncio.to_thread(consensus, store, req.dataset, req.partition, keys)
            if coverage and info and supported:
                return await asyncio.to_thread(
                    inspect_partition, store, req.dataset, req.partition, info, rows, set()
                )
            return info, rows
        if req.view in {"raw", "quality", "unambiguous"}:
            inspect = supported and (coverage or req.view == "quality")
            allowed = set()
            if inspect and api == "stk_premarket":
                self.check(ctx, "stock_basic")
                allowed = {n for n in PREMARKET_INPUTS if ctx.caller.allows(ctx.execution["job"], target=n)}
            if req.view == "raw":
                info = await asyncio.to_thread(store.info, req.dataset, req.partition)
                frame = None
            else:
                spec = API_REGISTRY.get(api)
                if not spec or not spec.sort_fields or (req.view == "unambiguous" and spec.mode != "daily"):
                    raise FlowError("invalid_request", "Use a daily dataset with declared keys")
                info, frame = await asyncio.to_thread(
                    unambiguous, store, req.dataset, req.partition, list(spec.sort_fields)
                )
            if not inspect or not info:
                return info, frame
            report, rows = await asyncio.to_thread(
                inspect_partition,
                store,
                req.dataset,
                req.partition,
                info,
                frame,
                allowed,
                req.reference_as_of,
            )
            return dict(report, view=req.view), rows
        if len(req.partition) != 8 or not req.partition.isdigit():
            raise FlowError("invalid_request", "Expected a YYYYMMDD partition")
        if req.view == "classified":
            if api not in AUCTIONS:
                raise FlowError("invalid_request", "Use stk_auction or etf_auction")
            for name in (*AUCTIONS, *AUCTIONS.values()):
                self.check(ctx, name)
            return await asyncio.to_thread(classified, store, api, req.partition)
        slot = req.dataset.rsplit("_", 1)[-1]
        if api not in {"rt_min", "rt_etf_min"} or slot not in SLOTS:
            raise FlowError("invalid_request", "Use a scheduled minute such as rt_min_0930")
        self.check(ctx, api + "_daily")
        traded = req.view == "traded"
        slots = SLOTS[: SLOTS.index(slot) + 1] if traded else [slot]
        return await asyncio.to_thread(live_view, store, api, req.partition, slots, traded=traded)


@register("tushare_coverage")
class Coverage(PartitionStep):
    input_model = Selection

    async def execute(self, ctx):
        req = ctx.request
        store = self.tushare.store
        ok = False
        info = None
        try:
            info, rows = await self.partition(ctx, coverage=True)
            if info and rows is None:
                spec = API_REGISTRY.get(source(req.dataset))
                # Parameterized single-symbol queries have a hashed partition
                # and must not be compared with the full market.
                if spec and spec.mode == "mins" and len(req.partition) == 8 and req.partition.isdigit():
                    self.check(ctx, "daily" if spec.market == "a_stock" else "fund_daily")
                    if spec.market == "a_etf":
                        self.check(ctx, "etf_basic")
                    info = await asyncio.to_thread(
                        minute_coverage, store, spec.market, req.dataset, req.partition, info
                    )
                else:
                    await asyncio.to_thread(store.resolve, req.dataset, req.partition, info["revision"])
            ok = _complete(info)
        except (ValueError, FileNotFoundError):
            pass
        ctx.response.answer = {"complete": ok, "partition": info}


def _complete(info):
    return bool(
        info
        and info.get("status") != "conflicted"
        and not info.get("excluded_rows")
        and not info.get("collapsed_rows")
        and not info.get("quality", {}).get("flagged")
        and not info.get("quality", {}).get("withheld")
        and info.get("expected") != 0
        and info.get("missing", []) == []
        and not info.get("unexpected")
    )


@register("tushare_read")
class Read(PartitionStep):
    input_model = Query

    async def execute(self, ctx):
        req = ctx.request
        store = self.tushare.store
        info, rows = await self.partition(ctx)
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

        ctx.response.answer = {"partition": info, "rows": await asyncio.to_thread(load)}
