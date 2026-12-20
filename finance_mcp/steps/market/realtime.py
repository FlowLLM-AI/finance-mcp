"""Sample live candles and spot prices."""

import asyncio
from datetime import datetime

from flowllm import BaseStep, FlowError, Request, register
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
    input_model = Live
    batch = None

    async def download(self, series):
        if series.dataset == "binance_daily":
            return await binance.current_day(series.symbol)
        return await commodities.spot(series.symbol)

    async def execute(self):
        ctx = self.context
        req = Live(**self.batch) if self.batch else ctx.request
        results = []
        if self.batch and not enabled(req.dataset):
            ctx.response.answer = []
            return
        for series in targets(ctx, [req.dataset], req.symbols, mode="live"):
            item: dict = {"dataset": series.dataset, "symbol": series.symbol}
            started = collection.clock(ctx)
            try:
                async with collecting(series.state):
                    checkpoint = checked(series.state, "quote.json")
                    if self.batch:
                        cached = await asyncio.to_thread(read, checkpoint, {}) or {}
                        if cached.get("slot") == started.replace(second=0, microsecond=0).isoformat():
                            continue
                    quote = await self.download(series)
                    if series.spec.frequency == "spot":
                        item.update(await asyncio.to_thread(series.publish, [quote]))
                    item.update(serialize(quote), received_at=datetime.now(SHANGHAI).isoformat())
                    if self.batch:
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
