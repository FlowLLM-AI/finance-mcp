"""Resolve a manual or scheduled historical download."""

import asyncio
from typing import Literal

from pydantic import Field
from reme.app import FlowError, Settings, register

from finance_mcp.core.steps import collection
from finance_mcp.core.steps.date_range import DateRange

from ..data.history import History
from .base import MarketStep


class Batch(DateRange):
    datasets: list[str] = Field(min_length=1)
    symbols: list[str] | None = Field(None, min_length=1)


class WindowSettings(Settings):
    window: Literal["daily", "check"] | None = None


@register("market_download")
class MarketDownload(MarketStep):
    input_model = Batch
    settings_model = WindowSettings

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        now = collection.clock(ctx)
        targets = self.downloads(ctx, req.datasets, req.symbols, mode="history", scheduled=scheduled)
        results = []
        for provider, series in targets:
            if (
                scheduled
                and self.settings.window == "daily"
                and now.hour == 0
                and series.dataset != "binance_daily"
            ):
                continue
            try:
                history = History(provider, req.start, req.end, req.days, self.settings.window)
                batch = await history.collect(series, now, scheduled=scheduled)
            except (FlowError, OSError, ValueError) as exc:
                batch = [{"dataset": series.dataset, "symbol": series.symbol, **collection.failure(exc)}]
            for item in batch:
                await asyncio.to_thread(collection.observe, series.root, ctx.execution["job"], now, item)
            results.extend(batch)
        return collection.finish(ctx, results)


class MarketDownloadSettings(WindowSettings, collection.FixedBatch[Batch]):
    pass


@register("scheduled_market_download")
class ScheduledMarketDownload(MarketDownload):
    input_model = None
    settings_model = MarketDownloadSettings
