"""Market dataset definitions shared with the website."""

import json
import re
from dataclasses import dataclass
from importlib.resources import files

SOURCES = json.loads(
    files("finance_mcp.plugins.finance.resources.market").joinpath("catalog.json").read_text(encoding="utf-8")
)


@dataclass(frozen=True)
class Dataset:
    symbols: tuple[str, ...]
    frequency: str
    unit: str
    key: str
    zone: str
    live: bool = False


CATALOG = {
    name: Dataset(
        tuple(spec["symbols"]), spec["frequency"], spec["unit"], spec["key"], spec["zone"], spec["live"]
    )
    for name, spec in SOURCES.items()
}


SYMBOL_PATTERN = r"^[A-Z0-9]{2,32}$"
BINANCE_COLUMNS: tuple[str, ...] = (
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


def valid_symbol(name, symbol):
    return bool(re.fullmatch(SYMBOL_PATTERN, symbol)) and (
        name.startswith("binance_") or symbol in CATALOG[name].symbols
    )


COLUMNS = {
    "binance_1min": BINANCE_COLUMNS,
    "binance_daily": BINANCE_COLUMNS,
    "wti_daily": ("trade_date", "close"),
    "metals_spot": ("quoted_at", "price"),
    "metals_daily": ("trade_date", "open", "high", "low", "close"),
}
