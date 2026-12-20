"""Shared Binance spot candle validation and live quotes."""

import re
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from ...utils.http import ProviderError, request

SYMBOL_PATTERN = r"^[A-Z0-9]{2,32}$"
URL = "https://data-api.binance.vision/api/v3/klines"
MINUTE_MS = 60_000
SHANGHAI = timezone(timedelta(hours=8))
COLUMNS: tuple[str, ...] = (
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_volume",
    "trade_count",
    "taker_buy_volume",
    "taker_buy_quote_volume",
)


def candle_values(row, expected: int, duration_ms: int = MINUTE_MS) -> tuple:
    if not isinstance(row, list) or len(row) != 12:
        raise ProviderError("invalid_kline")
    if type(row[0]) is not int or type(row[6]) is not int:
        raise ProviderError("invalid_kline")
    if row[0] != expected or row[6] != expected + duration_ms - 1:
        raise ProviderError("incomplete_klines")
    trades = row[8]
    if type(trades) is not int or not 0 <= trades < 2**63:
        raise ProviderError("invalid_kline")
    # Skip close time (derived) and the final unused field.
    try:
        values = [Decimal(str(v)) for v in (*row[1:6], row[7], row[9], row[10])]
    except InvalidOperation as error:
        raise ProviderError("invalid_kline") from error
    if not all(v.is_finite() and v >= 0 for v in values):
        raise ProviderError("invalid_kline")
    opened, high, low, close, volume, quote, buy, buy_quote = values
    if not (0 < low <= opened <= high and low <= close <= high) or buy > volume or buy_quote > quote:
        raise ProviderError("invalid_kline")
    return expected, opened, high, low, close, volume, quote, trades, buy, buy_quote


async def current_day(symbol: str) -> dict[str, datetime | Decimal | int | str]:
    """Read today's UTC+8 candle with the latest price as its live close."""
    if not re.fullmatch(SYMBOL_PATTERN, symbol):
        raise ValueError("Invalid Binance symbol")
    params = {
        "symbol": symbol,
        "interval": "1d",
        "timeZone": "8",
        "limit": 1,
    }
    rows = await request("GET", URL, params=params)
    if not isinstance(rows, list) or len(rows) != 1:
        raise ProviderError("incomplete_klines")
    midnight = datetime.now(SHANGHAI).replace(hour=0, minute=0, second=0, microsecond=0)
    values = candle_values(rows[0], int(midnight.timestamp()) * 1000, duration_ms=86_400_000)
    candle = dict(zip(COLUMNS, (midnight, *values[1:]), strict=True))
    return {"symbol": symbol, "closed": False, **candle}


async def history(symbol: str, start: datetime, end: datetime, *, daily: bool):
    """Fetch complete closed bars in [start, end), with exchange timestamps checked."""
    if not re.fullmatch(SYMBOL_PATTERN, symbol):
        raise ValueError("Invalid Binance symbol")
    duration = 86_400_000 if daily else MINUTE_MS
    zone = SHANGHAI if daily else UTC
    for bound in (start, end):
        if bound.utcoffset() is None:
            raise ValueError("Use timezone-aware datetimes")
        local = bound.astimezone(zone)
        if local.second or local.microsecond or (daily and (local.hour or local.minute)):
            raise ValueError("Use whole minutes or Shanghai midnights for daily candles")
    if start >= end or end > datetime.now(zone):
        raise ValueError("Expected a nonempty range of closed bars")
    first, stop = int(start.timestamp()) * 1000, int(end.timestamp()) * 1000
    interval = {"interval": "1d", "timeZone": "8"} if daily else {"interval": "1m"}
    records = []
    for cursor in range(first, stop, 1000 * duration):
        count = min(1000, (stop - cursor) // duration)
        params = {
            "symbol": symbol,
            **interval,
            "startTime": cursor,
            "endTime": cursor + count * duration - 1,
            "limit": count,
        }
        rows = await request("GET", URL, params=params)
        if not isinstance(rows, list) or len(rows) != count:
            raise ProviderError("incomplete_klines")
        for i, row in enumerate(rows):
            stamp, *values = candle_values(row, cursor + i * duration, duration)
            opened = datetime.fromtimestamp(stamp // 1000, zone)
            records.append(dict(zip(COLUMNS, (opened, *values), strict=True)))
    return records
