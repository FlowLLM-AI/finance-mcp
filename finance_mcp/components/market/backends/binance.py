from reme.app import register

from ..base import BaseMarket
from ..providers import binance


@register("binance")
class BinanceMarket(BaseMarket):
    datasets = ("binance_daily", "binance_1min")

    async def history(self, series, start, end, *, implicit):
        return await binance.history(series.symbol, start, end, daily=series.daily)

    async def realtime(self, symbol):
        return await binance.current_day(symbol)
