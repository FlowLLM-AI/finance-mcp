"""Daily WTI observations and Gold API prices."""

import csv
import io
import os
from datetime import UTC, date, datetime, time
from decimal import Decimal, InvalidOperation

from finance_mcp.core.http import ProviderError, request
from finance_mcp.plugins.finance.resources.market.catalog import CATALOG

WTI = "https://datahub.io/core/oil-prices/_r/-/data/wti-daily.csv"
GOLD = "https://api.gold-api.com"


def price(value):
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("invalid price")
    return number


async def wti():
    raw = await request("GET", WTI, raw=True, follow_redirects=True)
    try:
        # WTI prices may be negative. Holidays have no observation.
        records = [
            {"trade_date": date.fromisoformat(row["Date"]), "close": price(row["Price"])}
            for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        ]
        if not records or len({r["trade_date"] for r in records}) != len(records):
            raise ValueError
        return sorted(records, key=lambda r: r["trade_date"])
    except (KeyError, ValueError, InvalidOperation, TypeError, csv.Error) as exc:
        raise ProviderError("invalid_wti") from exc


async def spot(symbol):
    if symbol not in CATALOG["metals_spot"].symbols:
        raise ValueError("Invalid metal symbol")
    data = await request("GET", f"{GOLD}/price/{symbol}")
    try:
        stamp = datetime.fromisoformat(data["updatedAt"])
        value = price(data["price"])
        if data["symbol"] != symbol or stamp.utcoffset() is None or value <= 0:
            raise ValueError
        return {"quoted_at": stamp.astimezone(UTC), "price": value}
    except (KeyError, ValueError, TypeError, InvalidOperation) as exc:
        raise ProviderError("invalid_metal_quote") from exc


async def daily(symbol, day, admit):
    if symbol not in CATALOG["metals_daily"].symbols:
        raise ValueError("Invalid metal symbol")
    token = os.getenv("GOLD_API_KEY")
    if not token:
        raise ProviderError("missing_gold_api_key", retryable=False)
    start = int(datetime.combine(day, time.min, UTC).timestamp())
    params = {"startTimestamp": start, "endTimestamp": start + 86399}
    data = await request(
        "GET", f"{GOLD}/ohlc/{symbol}", headers={"x-api-key": token}, params=params, before_attempt=admit
    )
    try:
        if data.get("symbol", symbol) != symbol or any(data[k] != v for k, v in params.items()):
            raise ValueError
        values = {key: price(data[key]) for key in ("open", "high", "low", "close")}
        if not all(0 < values["low"] <= values[k] <= values["high"] for k in ("open", "close")):
            raise ValueError
        return {"trade_date": day, **values}
    except (AttributeError, KeyError, ValueError, TypeError, InvalidOperation) as exc:
        raise ProviderError("invalid_metal_day") from exc
