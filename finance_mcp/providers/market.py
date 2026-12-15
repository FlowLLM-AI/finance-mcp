from .http import request


class Binance:
    def __init__(self, url="https://api.binance.com/api/v3/klines"):
        self.url = url

    async def candles(self, symbol, start, end):
        return await request(
            "GET",
            self.url,
            params={
                "symbol": symbol,
                "interval": "1h",
                "limit": 1000,
                "startTime": int(start.timestamp() * 1000),
                "endTime": int(end.timestamp() * 1000) - 1,
            },
        )
