"""Discover, read and verify market data in this workspace."""

import asyncio
from abc import abstractmethod
from dataclasses import asdict

from reme_app import JobContext, register

from finance_mcp.plugins.finance.data.market.coverage import coverage
from finance_mcp.plugins.finance.data.market.history import bounds
from finance_mcp.plugins.finance.resources.market.catalog import CATALOG
from finance_mcp.plugins.finance.schema import MarketReadRequest, MarketSelection

from .. import collection
from .base import MarketStep


@register("market_catalog_step")
class MarketCatalogStep(MarketStep):
    async def run(self, ctx):
        return {
            key: {**asdict(CATALOG[key]), "enabled": provider.enabled}
            for key, provider in self.sources.items()
        }


class MarketQueryStep(MarketStep):
    @abstractmethod
    def read(self, series, start, end, request) -> dict:
        """Read one validated range without blocking the application."""

    async def run(self, ctx: JobContext[MarketSelection | MarketReadRequest]):
        req = ctx.request
        ((_, series),) = self.targets(ctx, [req.dataset], [req.symbol])
        latest = None if req.start or req.days else await asyncio.to_thread(series.latest)
        start, end = bounds(
            series, collection.clock(ctx), latest, start=req.start, end=req.end, days=req.days, download=False
        )
        answer = await asyncio.to_thread(self.read, series, start, end, req)
        result = {"dataset": req.dataset, "symbol": req.symbol, **answer}
        if start >= end and req.start:
            result["status"] = "not_closed"
        return result


@register("market_read_step")
class MarketReadStep(MarketQueryStep):
    input_model = MarketReadRequest

    def read(self, series, start, end, request: MarketReadRequest):
        return series.query(start, end, columns=request.columns, limit=request.limit, offset=request.offset)


@register("market_coverage_step")
class MarketCoverageStep(MarketQueryStep):
    input_model = MarketSelection

    def read(self, series, start, end, request: MarketSelection):
        return coverage(series, start, end)
