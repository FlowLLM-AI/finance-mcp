"""Choose the symbols that actually traded during a historical minute session."""

from math import isfinite

# Daily symbol -> (historical symbol, first listing, exclusive end).
# On 2025-02-14 daily contains both 302132.SZ and 300114.SZ. In contrast,
# 2016-10-14 has only 601360.SH in daily but only 601313.SH in stk_mins.
STOCK_CODE_CHANGES = {
    "302132.SZ": ("300114.SZ", "20100827", "20250217"),
    "001914.SZ": ("000043.SZ", "19940928", "20191216"),
    "001872.SZ": ("000022.SZ", "19930505", "20181226"),
    "601360.SH": ("601313.SH", "20120116", "20180228"),
}

# The old listing can disappear from etf_basic after conversion. Use its own
# fund_basic listing interval, which can end before the successor starts trading.
FUND_CODE_CHANGES = {
    "160812.SZ": ("184690.SZ", "19990421", "20140404"),
    "160813.SZ": ("184699.SZ", "19991126", "20141105"),
    "160918.SZ": ("184691.SZ", "19990518", "20140410"),
    "160919.SZ": ("184701.SZ", "20000110", "20141226"),
    "160641.SZ": ("184801.SZ", "20150930", "20250708"),
}
# Historical B shares traded before A shares were listed. Never relabel B as A
# or use this relationship to join returns across share classes.
FUND_SHARE_CLASSES = {
    "160513.SZ": ("150043.SZ", "20110902", "20140610"),
    "161505.SZ": ("150079.SZ", "20120608", "20140425"),
}
QUOTE_FIELDS = ("open", "high", "low", "close", "vol", "amount")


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


def historical_codes(daily, day: str, codes: set[str], *, fund: bool, details=None) -> set[str]:
    """Resolve a pinned daily roster without changing either source table."""
    changes = FUND_CODE_CHANGES | FUND_SHARE_CLASSES if fund else STOCK_CODE_CHANGES
    pairs = {new: old for new, (old, start, end) in changes.items() if start <= day < end}
    if not pairs:
        return codes

    quotes = _quotes(daily, day, [*pairs, *pairs.values()])
    targets = codes.copy()
    aliases, shares, volumes = {}, {}, {}
    for new, old in pairs.items():
        if fund and quotes.get(old):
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
