import asyncio
import os

from reme.app import register

from ...data.store import admit_gold
from ...providers import commodities
from ..base import BaseMarket


@register("metals")
class MetalsMarket(BaseMarket):
    datasets = ("metals_daily", "metals_spot")

    @property
    def enabled(self) -> bool:
        return os.getenv("FINANCE_METALS_ENABLED", "1") == "1" and (
            self.key == "metals_spot" or bool(os.getenv("GOLD_API_KEY"))
        )

    async def history(self, series, start, end, *, implicit):
        async def admit():
            await asyncio.to_thread(admit_gold, series.root)

        return [await commodities.daily(series.symbol, start.date(), admit)]

    async def realtime(self, symbol):
        return await commodities.spot(symbol)
