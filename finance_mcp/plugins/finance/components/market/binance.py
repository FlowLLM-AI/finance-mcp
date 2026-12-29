from reme_app import register

from finance_mcp.plugins.finance.providers.market import binance

from .base import BaseMarket


@register("binance")
class BinanceMarket(BaseMarket):
    datasets = ("binance_daily", "binance_1min")

    async def history(self, series, start, end, *, implicit):
        return await binance.history(series.symbol, start, end, daily=series.daily)

    async def realtime(self, symbol):
        return await binance.current_day(symbol)
