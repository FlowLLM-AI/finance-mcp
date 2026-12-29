"""Resolve a manual or scheduled historical download."""

from reme_app import FlowError, register

from finance_mcp.plugins.finance.data.market.history import History
from finance_mcp.plugins.finance.schema import (
    MarketDownloadRequest,
    MarketDownloadSettings,
    MarketWindowSettings,
)

from .. import collection
from .base import MarketStep


@register("market_download_step")
class MarketDownloadStep(MarketStep):
    input_model = MarketDownloadRequest
    settings_model = MarketWindowSettings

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
                await collection.record(ctx, series.root, now, item)
            results.extend(batch)
        return collection.finish(ctx, results)


@register("scheduled_market_download_step")
class ScheduledMarketDownloadStep(MarketDownloadStep):
    input_model = None
    settings_model = MarketDownloadSettings
