"""Discover, read and verify market data in this workspace."""

import asyncio
from dataclasses import asdict

from flowllm import register
from pydantic import Field, model_validator

from ...components.market.base import BaseMarket
from ...components.market.catalog import CATALOG, COLUMNS
from ...components.market.coverage import coverage
from ...components.market.history import bounds
from ..shared import collection
from ..shared.date_range import DateRange
from .base import allowed, targets


class Selection(DateRange):
    dataset: str
    symbol: str


class Query(Selection):
    columns: list[str] | None = Field(None, min_length=1)
    limit: int = Field(2000, ge=1, le=10000, strict=True)
    offset: int = Field(0, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_columns(self):
        if self.columns and set(self.columns).difference(COLUMNS.get(self.dataset, ())):
            raise ValueError("Unknown column")
        return self


@register("market_catalog")
class MarketCatalog(collection.DataStep):
    async def run(self, ctx):
        result = {}
        for name, spec in CATALOG.items():
            symbols = [s for s in spec.symbols if allowed(ctx, name, s)]
            if symbols:
                result[name] = {**asdict(spec), "symbols": symbols}
        for name, provider in (await collection.providers(ctx, BaseMarket, result)).items():
            result[name]["enabled"] = provider.enabled
        ctx.response.answer = result


class LocalMarket(collection.DataStep):
    async def run(self, ctx):
        req = ctx.request
        (series,) = targets(ctx, [req.dataset], [req.symbol])
        latest = None if req.start or req.days else await asyncio.to_thread(series.latest)
        start, end = bounds(
            series, collection.clock(ctx), latest, start=req.start, end=req.end, days=req.days, download=False
        )
        if isinstance(req, Query):
            answer = await asyncio.to_thread(series.query, start, end, req)
        else:
            answer = await asyncio.to_thread(coverage, series, start, end)
        ctx.response.answer = {"dataset": req.dataset, "symbol": req.symbol, **answer}
        if start >= end and req.start:
            ctx.response.answer["status"] = "not_closed"


@register("market_read")
class MarketRead(LocalMarket):
    input_model = Query


@register("market_coverage")
class MarketCoverage(LocalMarket):
    input_model = Selection
