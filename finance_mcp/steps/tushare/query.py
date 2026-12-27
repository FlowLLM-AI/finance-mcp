"""Validate the main dataset and any data used to derive the requested view."""

import asyncio

from reme.app import FlowError, register

from ...components.tushare.api import CATALOG
from ...components.tushare.query.reader import InvalidColumns, PartitionView
from ...components.tushare.store import Market
from ..shared.collection import DataStep
from .base import Query, Selection, TushareStep


@register("tushare_catalog")
class Catalog(DataStep):
    async def run(self, ctx):
        return dict(CATALOG)


class PartitionStep(TushareStep):
    def selection(self, ctx, *, coverage=False):
        req = ctx.request
        view = PartitionView(req.dataset, req.partition, req.view, req.reference_as_of)
        self.check(view.api)
        try:
            required, optional = view.references(coverage)
        except ValueError as error:
            raise FlowError("invalid_request", str(error)) from error
        for name in required:
            self.check(name)
        return view, set(optional).intersection(CATALOG)


@register("tushare_coverage")
class Coverage(PartitionStep):
    input_model = Selection

    async def run(self, ctx):
        view, allowed = self.selection(ctx, coverage=True)
        return await asyncio.to_thread(view.coverage, Market.from_resource(ctx.paths.resource), allowed)


@register("tushare_read")
class Read(PartitionStep):
    input_model = Query

    async def run(self, ctx):
        req = ctx.request
        view, allowed = self.selection(ctx)
        store = Market.from_resource(ctx.paths.resource)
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
        return {"partition": info, "rows": page}
