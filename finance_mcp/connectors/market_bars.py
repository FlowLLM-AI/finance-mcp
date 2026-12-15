from datetime import UTC, datetime, timedelta

from ..data import BaseDataConnector, Page, Resource, ResourceKey, content_revision
from ..data.checkpoint import gaps
from ..data.models import utcnow
from .cls_news import canonical


class MarketBarsConnector(BaseDataConnector):
    def __init__(self, instance, client, symbol="BTCUSDT"):
        self.instance, self.client, self.symbol = instance, client, symbol

    async def fetch(self, request):
        a, b = request.window
        rows = await self.client.candles(self.symbol, a, b)
        items = []
        windows = []
        for row in rows:
            start = datetime.fromtimestamp(row[0] / 1000, UTC)
            end = start + timedelta(hours=1)
            if not a <= start < end <= min(b, utcnow()):
                continue
            if row[6] + 1 != int(end.timestamp() * 1000):
                raise ValueError("invalid candle interval")
            body = {
                "symbol": self.symbol,
                "interval": "1h",
                "open_time": start.isoformat(),
                "open": row[1],
                "high": row[2],
                "low": row[3],
                "close": row[4],
                "volume": row[5],
            }
            key = ResourceKey(
                self.instance, f"binance/{self.symbol}/1h/{row[0]}", content_revision(canonical(body))
            )
            items.append(Resource(key=key, body=body, published_at=start))
            windows.append((start, end))
        return Page(items=tuple(items), complete_through=b, gaps=gaps(request.window, windows))
