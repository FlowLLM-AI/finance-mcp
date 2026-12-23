"""Sample live candles and spot prices."""

import asyncio
from datetime import datetime

from flowllm import BaseStep, FlowError, Request, Settings, register
from pydantic import Field

from ...components.market import binance, commodities
from ...components.market.store import serialize
from ...utils.dates import SHANGHAI
from ...utils.files import atomic, checked, collecting, read
from ...utils.http import ProviderError
from ..shared import collection
from .base import enabled, targets


class Live(Request):
    dataset: str
    symbols: list[str] | None = Field(None, min_length=1)


@register("market_realtime")
class MarketRealtime(BaseStep):
    supports_targets = True
    input_model = Live

    async def download(self, series):
        if series.dataset == "binance_daily":
            return await binance.current_day(series.symbol)
        return await commodities.spot(series.symbol)

    async def execute(self, ctx):
        scheduled = isinstance(self.settings, MarketRealtimeSettings)
        req = self.settings.batch if scheduled else ctx.request
        results = []
        if scheduled and not enabled(req.dataset):
            ctx.response.answer = []
            return
        for series in targets(ctx, [req.dataset], req.symbols, mode="live"):
            item: dict = {"dataset": series.dataset, "symbol": series.symbol}
            started = collection.clock(ctx)
            try:
                async with collecting(series.state):
                    checkpoint = checked(series.state, "quote.json")
                    if scheduled:
                        cached = await asyncio.to_thread(read, checkpoint, {}) or {}
                        if cached.get("slot") == started.replace(second=0, microsecond=0).isoformat():
                            continue
                    quote = await self.download(series)
                    if series.spec.frequency == "spot":
                        item.update(await asyncio.to_thread(series.publish, [quote]))
                    item.update(serialize(quote), received_at=datetime.now(SHANGHAI).isoformat())
                    if scheduled:
                        await asyncio.to_thread(
                            atomic, checkpoint, {"slot": started.replace(second=0, microsecond=0).isoformat()}
                        )
            except (ProviderError, OSError, ValueError, FlowError) as exc:
                item.update(
                    error=getattr(exc, "code", "storage_error"), retryable=getattr(exc, "retryable", False)
                )
            await asyncio.to_thread(collection.observe, series.root, ctx.execution["job"], started, item)
            results.append(item)
        collection.finish(ctx, results)


class MarketRealtimeSettings(Settings):
    batch: Live


@register("scheduled_market_realtime")
class ScheduledMarketRealtime(MarketRealtime):
    input_model = None
    settings_model = MarketRealtimeSettings
