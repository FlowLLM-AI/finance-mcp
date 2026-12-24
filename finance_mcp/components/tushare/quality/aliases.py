"""Determine historical minute symbols and their daily volume checks."""

from decimal import Decimal
from math import isfinite

# T21 in the Tushare field notes. Some archived 15-minute Shanghai volumes
# are about 100x too large even though all 17 timestamps and prices pass.
# The native feed now has more precision than old_vol / 100. Re-fetch a
# mismatching symbol and verify its total, never rescale the saved bars.
SHANGHAI_VOLUME_DAYS = frozenset(
    {"20240403", "20240419", "20240426", "20240430", "20240524", "20240531", "20240614"}
)

# Daily symbol -> (historical symbol, first listing, exclusive end).
# On 2025-02-14 daily contains both 302132.SZ and 300114.SZ. In contrast,
# 2016-10-14 has only 601360.SH in daily but only 601313.SH in stk_mins.
STOCK_CODE_CHANGES = {
    "302132.SZ": ("300114.SZ", "20100827", "20250217"),
    "001914.SZ": ("000043.SZ", "19940928", "20191216"),
    "001872.SZ": ("000022.SZ", "19930505", "20181226"),
    "601360.SH": ("601313.SH", "20120116", "20180228"),
    # Shanghai Pharmaceuticals changed its exchange code on 2010-03-05.
    # Earlier daily bars are backdated, including days with only the new symbol.
    "601607.SH": ("600849.SH", "19940324", "20100305"),
}

# The old listing can disappear from etf_basic after conversion. Use its own
# fund_basic listing interval, which can end before the successor starts trading.
FUND_CODE_CHANGES = {
    "165313.SZ": ("150003.SZ", "20080919", "20130318"),
    "160916.SZ": ("150002.SZ", "20070907", "20120727"),
    "160512.SZ": ("184705.SZ", "20000517", "20110422"),
    "160211.SZ": ("184703.SZ", "20000630", "20091019"),
    "161810.SZ": ("184706.SZ", "20010808", "20090701"),
    "160812.SZ": ("184690.SZ", "19990421", "20140404"),
    "160813.SZ": ("184699.SZ", "19991126", "20141105"),
    "160918.SZ": ("184691.SZ", "19990518", "20140410"),
    "160919.SZ": ("184701.SZ", "20000110", "20141226"),
    "160641.SZ": ("184801.SZ", "20150930", "20250708"),
    # The 184688.SZ delist_date in fund_basic is the record date. It still
    # traded on Feb 8. The exchange notice ends the listing on Feb 18.
    "159925.SZ": ("184688.SZ", "19980407", "20130218"),
    "160133.SZ": ("184698.SZ", "19990920", "20140703"),
}
# Some fund_daily rows carry an extra digit or letter. etf_mins uses the
# six-digit symbol. Only these observed pairs and sessions are confirmed.
# Never strip suffixes globally or replace a session's own six-digit quote.
FUND_DAILY_VARIANTS = {
    "1618111.SZ": ("161811.SZ", "20091030", "20140107"),
    "1642051.SZ": ("164205.SZ", "20100917", "20150507"),
    "1601231.SZ": ("160123.SZ", "20110725", "20160817"),
    "5010021.SH": ("501002.SH", "20181224", "20181225"),
    "5020001.SH": ("502000.SH", "20181224", "20181225"),
    "5020201.SH": ("502020.SH", "20181224", "20181225"),
    "5020561.SH": ("502056.SH", "20181224", "20181225"),
    "161022A.SZ": ("161022.SZ", "20210816", "20210817"),
    "1610221.SZ": ("161022.SZ", "20240130", "20240131"),
}
# Historical B shares traded before A shares were listed. Never relabel B as A
# or use this relationship to join returns across share classes.
FUND_SHARE_CLASSES = {
    "160513.SZ": ("150043.SZ", "20110902", "20140610"),
    "161505.SZ": ("150079.SZ", "20120608", "20140425"),
}
QUOTE_FIELDS = ("open", "high", "low", "close", "vol", "amount")


def shanghai_volumes(daily, day, codes, *, fund):
    """Return exact daily share/unit totals for the affected 15-minute series."""
    targets = {c for c in codes if c.endswith(".SH") and (not fund or c.startswith(("51", "56", "58")))}
    if not targets:
        return {}
    if not {"ts_code", "trade_date", "vol"}.issubset(daily.columns):
        raise ValueError(f"Missing daily volume fields on {day}")
    volumes = {}
    for code, date, lots in daily.select("ts_code", "trade_date", "vol").iter_rows():
        if code not in targets:
            continue
        if (
            code in volumes
            or str(date) != day
            or type(lots) not in (int, float)
            or not isfinite(lots)
            or lots < 0
        ):
            raise ValueError(f"Invalid daily volume for {code} on {day}")
        # Avoid floating-point drift for large totals such as 5,593,514.93 lots.
        units = Decimal(str(lots)) * 100
        if units != int(units):
            raise ValueError(f"Fractional daily units for {code} on {day}")
        volumes[code] = int(units)
    if volumes.keys() != targets:
        raise ValueError(f"Missing daily volume on {day}")
    return volumes


def _quotes(daily, day, symbols):
    import polars as pl

    columns = ("ts_code", "trade_date", *QUOTE_FIELDS)
    if not set(columns).issubset(daily.columns):
        return {}
    rows = daily.filter(pl.col("ts_code").is_in(symbols)).select(columns)
    quotes = {}
    for code, date, *values in rows.iter_rows():
        valid = str(date) == day and all(type(x) in (int, float) and isfinite(x) and x >= 0 for x in values)
        # Keep an invalid or repeated row distinct from an absent old symbol.
        quotes[code] = values if valid and code not in quotes else None
    return quotes


def historical_codes(
    daily, day: str, codes: set[str], *, fund: bool, details=None, fund_symbols=None
) -> set[str]:
    """Resolve a pinned daily roster without changing either source table."""
    changes = FUND_CODE_CHANGES | FUND_SHARE_CLASSES if fund else STOCK_CODE_CHANGES
    pairs = {new: old for new, (old, start, end) in changes.items() if start <= day < end}
    variants = {
        source: symbol
        for source, (symbol, start, end) in FUND_DAILY_VARIANTS.items()
        if fund and start <= day < end and fund_symbols is not None and symbol in fund_symbols
    }
    if not pairs and not variants:
        return codes

    quotes = _quotes(daily, day, [*pairs, *pairs.values(), *variants])
    targets = codes.copy()
    aliases, shares, volumes = {}, {}, {}
    for source, symbol in variants.items():
        if symbol in codes or source not in daily["ts_code"]:
            continue
        quote = quotes.get(source)
        if not quote:
            raise ValueError(f"Invalid or repeated fund_daily quote for {source} on {day}")
        targets.discard(source)
        targets.add(symbol)
        aliases[source] = symbol
        volumes[symbol] = round(quote[QUOTE_FIELDS.index("vol")] * 100, 6)
    for new, old in pairs.items():
        if fund and quotes.get(old):
            # Most 184801.SZ sessions have no successor row at all. Require
            # the historical fund's own volume even when no alias is removed.
            if old not in codes:
                volumes[old] = round(quotes[old][QUOTE_FIELDS.index("vol")] * 100, 6)
            targets.add(old)
        quote = quotes.get(new)
        if new not in codes or not quote:
            continue
        # A fund conversion needs both daily rows. For stocks the dated code
        # change also covers a lone backdated new symbol. Conflicts stay visible.
        if (fund or old in quotes) and quotes.get(old) != quote:
            continue
        targets.discard(new)
        targets.add(old)
        if new in FUND_SHARE_CLASSES:
            shares[new] = old
        else:
            aliases[new] = old
        if fund or old not in quotes:
            # Daily volume is in lots of 100. Minute volume is in shares or units.
            volumes[old] = round(quote[QUOTE_FIELDS.index("vol")] * 100, 6)
    if details is not None and targets != codes:
        details.update(raw_expected=len(codes), expected=len(targets), raw_missing=sorted(codes - targets))
        if aliases:
            details["aliases"] = aliases
        if shares:
            details["historical_share_classes"] = shares
        if volumes:
            details["expected_volume"] = volumes
    return targets


# T33. The reported daily volume and close end at 14:45. All five native
# frequencies include the final 1,100 units, with a close equal to the next
# session's pre_close. Pin the relevant daily values, independent of Parquet
# serialization, and record both input revisions for every application.
TAIL_DAY = "20200225"
TAIL_CODE = "184801.SZ"
TAIL_NEXT = "20200226"
TAIL_UNITS = 28_100


def reviewed_tail(store, daily, revision, details):
    import polars as pl

    fields = ("trade_date", "pre_close", *QUOTE_FIELDS)
    if not set(fields) <= set(daily.columns):
        return None
    values = daily.filter(pl.col("ts_code") == TAIL_CODE).select(fields).rows()
    if values != [(TAIL_DAY, 91.898, 91.8, 91.974, 91.8, 91.936, 270.0, 2479.257)]:
        return None
    if not store.info("fund_daily", TAIL_NEXT):
        return None
    following = store.snapshot(["fund_daily"], TAIL_NEXT, TAIL_NEXT)
    frame = following.table("fund_daily", TAIL_NEXT)
    if not {"trade_date", "pre_close", "ts_code"} <= set(frame.columns):
        return None
    prices = frame.filter(pl.col("ts_code") == TAIL_CODE).select("trade_date", "pre_close").rows()
    if prices != [(TAIL_NEXT, 91.816)]:
        return None
    next_revision = following.partitions["fund_daily"][TAIL_NEXT]
    details["expected_volume"][TAIL_CODE] = TAIL_UNITS
    details["volume_exception"] = {
        "ts_code": TAIL_CODE,
        "day": TAIL_DAY,
        "reason": "daily_matches_1445_volume_and_close",
        "daily_volume": 27000,
        "minute_volume": TAIL_UNITS,
        "difference": 1100,
        "daily_revision": revision,
        "next_day": TAIL_NEXT,
        "next_revision": next_revision,
        "next_pre_close": 91.816,
        "reviewed_minutes": [1, 5, 15, 30, 60],
    }
    return next_revision


def tail_mismatch(frame, day, exception):
    """Require both checkpoints of the reviewed session, including the original amounts."""
    if day != TAIL_DAY or not exception or exception["ts_code"] != TAIL_CODE:
        return False
    bars = frame[frame.ts_code == TAIL_CODE]
    if bars.empty:
        return False
    bars = bars.sort_values("trade_time")
    early = bars[bars.trade_time <= "2020-02-25 14:45:00"]
    return not (
        len(early)
        and early.vol.sum() == 27000
        and early.close.iloc[-1] == 91.936
        and abs(early.amount.sum() - 2479257.50) < 0.005
        and bars.vol.sum() == TAIL_UNITS
        and bars.close.iloc[-1] == 91.816
        and abs(bars.amount.sum() - 2580290.90) < 0.005
    )
