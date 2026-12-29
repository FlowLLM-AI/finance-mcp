from reme_app import register

from finance_mcp.plugins.finance.providers.market import commodities

from .base import BaseMarket


@register("wti")
class WtiMarket(BaseMarket):
    datasets = ("wti_daily",)

    async def history(self, series, start, end, *, implicit):
        rows = await commodities.wti()
        # Published observations can lag the clock by several days.
        first = min(start.date(), rows[-7:][0]["trade_date"]) if implicit else start.date()
        return [r for r in rows if first <= r["trade_date"] < end.date()]
