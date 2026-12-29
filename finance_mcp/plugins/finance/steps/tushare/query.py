"""Validate the main dataset and any data used to derive the requested view."""

import asyncio

from reme_app import FlowError, JobContext, register

from finance_mcp.plugins.finance.data.tushare import Market
from finance_mcp.plugins.finance.data.tushare.query.reader import InvalidColumns, PartitionView
from finance_mcp.plugins.finance.resources.tushare.api import CATALOG
from finance_mcp.plugins.finance.schema import TushareReadRequest, TushareSelection

from .. import DataStep
from .base import check_dataset


@register("tushare_catalog_step")
class TushareCatalogStep(DataStep):
    async def run(self, ctx):
        return dict(CATALOG)


def selection(req: TushareSelection, *, coverage=False):
    view = PartitionView(req.dataset, req.partition, req.view, req.reference_as_of)
    check_dataset(view.api)
    try:
        required, optional = view.references(coverage)
    except ValueError as error:
        raise FlowError("invalid_request", str(error)) from error
    for name in required:
        check_dataset(name)
    return view, set(optional).intersection(CATALOG)


@register("tushare_coverage_step")
class TushareCoverageStep(DataStep):
    input_model = TushareSelection

    async def run(self, ctx: JobContext[TushareSelection]):
        view, allowed = selection(ctx.request, coverage=True)
        return await asyncio.to_thread(view.coverage, Market.from_resource(ctx.paths.resource), allowed)


@register("tushare_read_step")
class TushareReadStep(DataStep):
    input_model = TushareReadRequest

    async def run(self, ctx: JobContext[TushareReadRequest]):
        req = ctx.request
        view, allowed = selection(req)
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
