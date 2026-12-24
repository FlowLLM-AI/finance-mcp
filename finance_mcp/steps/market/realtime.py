"""Sample live candles and spot prices."""

import asyncio
from datetime import datetime

from flowllm import FlowError, Request, register
from pydantic import Field

from ...components.market.store import serialize
from ...utils.dates import SHANGHAI
from ...utils.files import collecting, commit
from ...utils.http import ProviderError
from ..shared import collection
from .base import downloads


class Live(Request):
    dataset: str
    symbols: list[str] | None = Field(None, min_length=1)


@register("market_realtime")
class MarketRealtime(collection.DataStep):
    input_model = Live

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        results = []
        targets = await downloads(ctx, [req.dataset], req.symbols, mode="live", scheduled=scheduled)
        for provider, series in targets:
            item: dict = {"dataset": series.dataset, "symbol": series.symbol}
            started = collection.clock(ctx)
            slot = started.replace(second=0, microsecond=0).isoformat()
            try:
                async with collecting(series.state):
                    if scheduled:
                        cached = await asyncio.to_thread(series.checkpoint, "quote")
                        if cached.get("slot") == slot:
                            continue
                    quote = await provider.realtime(series.symbol)
                    if series.spec.frequency == "spot":
                        item.update(await commit(series.publish, [quote]))
                    item.update(serialize(quote), received_at=datetime.now(SHANGHAI).isoformat())
                    if scheduled:
                        await commit(series.record, "quote", {"slot": slot})
            except (ProviderError, OSError, ValueError, FlowError) as exc:
                item.update(collection.failure(exc))
            await asyncio.to_thread(collection.observe, series.root, ctx.execution["job"], started, item)
            results.append(item)
        collection.finish(ctx, results)


@register("scheduled_market_realtime")
class ScheduledMarketRealtime(MarketRealtime):
    input_model = None
    settings_model = collection.FixedBatch[Live]
