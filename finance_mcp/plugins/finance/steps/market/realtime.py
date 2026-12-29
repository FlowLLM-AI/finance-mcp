"""Sample live candles and spot prices."""

from reme_app import FlowError, register

from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.schema import FixedBatch, MarketRealtimeRequest

from .. import collection
from .base import MarketStep


@register("market_realtime_step")
class MarketRealtimeStep(MarketStep):
    input_model = MarketRealtimeRequest

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        results = []
        targets = self.downloads(ctx, [req.dataset], req.symbols, mode="live", scheduled=scheduled)
        for provider, series in targets:
            item: dict = {"dataset": series.dataset, "symbol": series.symbol}
            started = collection.clock(ctx)
            slot = started.replace(second=0, microsecond=0).isoformat() if scheduled else None
            try:
                quote = await series.collect_quote(provider.realtime, slot=slot)
                if quote is None:
                    continue
                item.update(quote)
            except (ProviderError, OSError, ValueError, FlowError) as exc:
                item.update(collection.failure(exc))
            await collection.record(ctx, series.root, started, item)
            results.append(item)
        return collection.finish(ctx, results)


@register("scheduled_market_realtime_step")
class ScheduledMarketRealtimeStep(MarketRealtimeStep):
    input_model = None
    settings_model = FixedBatch[MarketRealtimeRequest]
