"""Authorize the main dataset and any data used to derive the requested view."""

import asyncio

from flowllm import FlowError, register

from ...components.tushare.api import CATALOG
from ...components.tushare.query.reader import InvalidColumns, PartitionView
from ..shared.collection import DataStep
from .base import Query, Selection, TushareStep


@register("tushare_catalog")
class Catalog(DataStep):
    async def run(self, ctx):
        ctx.response.answer = {
            k: v for k, v in CATALOG.items() if ctx.caller.allows(ctx.execution["job"], target=k)
        }


class PartitionStep(TushareStep):
    def selection(self, ctx, *, coverage=False):
        req = ctx.request
        view = PartitionView(req.dataset, req.partition, req.view, req.reference_as_of)
        self.check(ctx, view.api)
        try:
            required, optional = view.references(coverage)
        except ValueError as error:
            raise FlowError("invalid_request", str(error)) from error
        for name in required:
            self.check(ctx, name)
        allowed = {name for name in optional if ctx.caller.allows(ctx.execution["job"], target=name)}
        return view, allowed


@register("tushare_coverage")
class Coverage(PartitionStep):
    input_model = Selection

    async def run(self, ctx):
        view, allowed = self.selection(ctx, coverage=True)
        ctx.response.answer = await asyncio.to_thread(view.coverage, self.tushare.store, allowed)


@register("tushare_read")
class Read(PartitionStep):
    input_model = Query

    async def run(self, ctx):
        req = ctx.request
        view, allowed = self.selection(ctx)
        store = self.tushare.store
        info, rows = await asyncio.to_thread(view.load, store, allowed)
        if not info:
            raise FlowError("not_found")
        if rows is None and info.get("status") == "conflicted" and not req.allow_conflicts:
            raise FlowError("invalid_request", "Conflicting records. Use allow_conflicts=true for raw rows.")
        try:
            page = await asyncio.to_thread(
                view.page, store, info, rows, offset=req.offset, limit=req.limit, columns=req.columns
            )
        except InvalidColumns as error:
            raise FlowError("invalid_request", str(error)) from error
        ctx.response.answer = {"partition": info, "rows": page}
