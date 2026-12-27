"""Discover, read and verify market data in this workspace."""

import asyncio
from dataclasses import asdict

from pydantic import Field, model_validator
from reme.app import register

from ...components.market.catalog import CATALOG, COLUMNS
from ...components.market.coverage import coverage
from ...components.market.history import bounds
from ..shared import collection
from ..shared.date_range import DateRange
from .base import MarketStep


class Selection(DateRange):
    dataset: str = Field(
        description="Dataset from market_catalog.",
        json_schema_extra={"description_zh": "market_catalog 返回的数据集。"},
    )
    symbol: str = Field(
        description="Symbol for the selected dataset.",
        json_schema_extra={"description_zh": "所选数据集的标的代码。"},
    )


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
class MarketCatalog(MarketStep):
    async def run(self, ctx):
        return {
            key: {**asdict(CATALOG[key]), "enabled": provider.enabled}
            for key, provider in collection.by_key(self.providers).items()
        }


class LocalMarket(MarketStep):
    async def run(self, ctx):
        req = ctx.request
        ((_, series),) = self.targets(ctx, [req.dataset], [req.symbol])
        latest = None if req.start or req.days else await asyncio.to_thread(series.latest)
        start, end = bounds(
            series, collection.clock(ctx), latest, start=req.start, end=req.end, days=req.days, download=False
        )
        if isinstance(req, Query):
            answer = await asyncio.to_thread(series.query, start, end, req)
        else:
            answer = await asyncio.to_thread(coverage, series, start, end)
        result = {"dataset": req.dataset, "symbol": req.symbol, **answer}
        if start >= end and req.start:
            result["status"] = "not_closed"
        return result


@register("market_read")
class MarketRead(LocalMarket):
    input_model = Query


@register("market_coverage")
class MarketCoverage(LocalMarket):
    input_model = Selection
