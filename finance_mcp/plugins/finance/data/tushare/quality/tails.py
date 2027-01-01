"""Session-specific evidence for the early Shenzhen fund daily cutoff (T33 and T34)."""

from typing import NamedTuple

from .aliases import QUOTE_FIELDS
from .intraday import daily_units

TAIL_DAY = "20200225"
TAIL_NEXT = "20200226"


class Totals(NamedTuple):
    units: int
    amount: float
    close: float


class Evidence(NamedTuple):
    # Daily pre-close, OHLC, lots and thousands of CNY. Minute totals use units and CNY.
    daily: tuple[float, ...]
    at_1445: Totals
    final: Totals
    at_1448: Totals | None = None
    five_minute_cents: int = 0


# Five native frequencies from the same provider agreed on interval
# volumes. 14:48 is observable only in the one-minute stream.
REVIEWED = {
    "184801.SZ": Evidence(
        (91.898, 91.8, 91.974, 91.8, 91.936, 270.0, 2479.257),
        Totals(27000, 2479257.50, 91.936),
        Totals(28100, 2580290.90, 91.816),
    ),
    "160726.SZ": Evidence(
        (1.445, 1.432, 1.455, 1.404, 1.441, 24688.44, 3525.387),
        Totals(2468844, 3525387.47, 1.441),
        Totals(2826751, 4039578.00, 1.433),
        Totals(2468844, 3525387.47, 1.441),
    ),
    "166024.SZ": Evidence(
        (0.956, 0.95, 0.955, 0.939, 0.955, 68748.12, 6493.218),
        Totals(6694812, 6321417.23, 0.951),
        Totals(6972812, 6586356.43, 0.951),
        Totals(6874812, 6493218.83, 0.955),
    ),
    "166025.SZ": Evidence(
        (1.32, 1.27, 1.318, 1.27, 1.308, 46629.07, 6042.86),
        Totals(4541707, 5884265.59, 1.306),
        Totals(4802207, 6224755.29, 1.307),
        Totals(4662907, 6042860.29, 1.308),
        five_minute_cents=-1,
    ),
    "169106.SZ": Evidence(
        (1.056, 1.055, 1.055, 1.048, 1.052, 80246.08, 8435.138),
        Totals(8023508, 8433981.63, 1.051),
        Totals(8034608, 8445658.83, 1.052),
        Totals(8024608, 8435138.83, 1.052),
    ),
}


def reviewed_tails(store, daily, codes, revision, details):
    """Only extend the strict volume map for exact, unique daily observations."""
    import polars as pl

    candidates = codes & REVIEWED.keys()
    if not candidates:
        return None
    # A changed or unavailable following quote must restore the strict daily
    # check, including when the historical symbol itself is already listed.
    volumes = details.setdefault("expected_volume", {})
    actual = daily_units(daily, TAIL_DAY, candidates, {})
    volumes.update(actual)
    fields = ("trade_date", "pre_close", *QUOTE_FIELDS)
    if not set(fields) <= set(daily.columns) or not store.info("fund_daily", TAIL_NEXT):
        return None
    following = store.snapshot(["fund_daily"], TAIL_NEXT, TAIL_NEXT)
    frame = following.table("fund_daily", TAIL_NEXT)
    if not {"trade_date", "pre_close", "ts_code"} <= set(frame.columns):
        return None
    next_revision = following.partitions["fund_daily"][TAIL_NEXT]
    exceptions = {}
    for code in sorted(candidates):
        case = REVIEWED[code]
        values = daily.filter(pl.col("ts_code") == code).select(fields).rows()
        prices = frame.filter(pl.col("ts_code") == code).select("trade_date", "pre_close").rows()
        if values != [(TAIL_DAY, *case.daily)] or prices != [(TAIL_NEXT, case.final.close)]:
            continue
        volumes[code] = case.final.units
        boundary = case.at_1448 or case.at_1445
        exceptions[code] = {
            "day": TAIL_DAY,
            "daily_revision": revision,
            "next_day": TAIL_NEXT,
            "next_revision": next_revision,
            "next_pre_close": case.final.close,
            "daily_match": "14:48" if case.at_1448 else "14:45",
            "daily_volume": boundary.units,
            "minute_volume": case.final.units,
            "difference": case.final.units - boundary.units,
            "reviewed_minutes": [1, 5, 15, 30, 60],
        }
    if exceptions:
        details["volume_exceptions"] = exceptions
        return next_revision
    return None


def tail_mismatches(frame, day, exceptions):
    """Verify checkpoint and final totals independently for every present reviewed code."""
    if day != TAIL_DAY or not exceptions:
        return set()
    bad = set()
    selected = frame[frame.ts_code.isin(list(exceptions))]
    for code, bars in selected.sort_values("trade_time").groupby("ts_code"):
        case = REVIEWED[code]
        freq = bars.freq.iloc[0]
        points = {"14:45": case.at_1445, "15:00": case.final}
        if freq == "1min" and case.at_1448:
            points["14:48"] = case.at_1448
        for stamp, target in points.items():
            end = f"2020-02-25 {stamp}:00"
            part = bars[bars.trade_time <= end]
            # One separately rounded 5-minute amount differs by a cent at both boundaries.
            cents = case.five_minute_cents if freq == "5min" else 0
            if (
                part.empty
                or part.trade_time.iloc[-1] != end
                or part.vol.sum() != target.units
                or part.close.iloc[-1] != target.close
                or not abs(part.amount.sum() - (target.amount + cents / 100)) < 0.005
            ):
                bad.add(code)
                break
    return bad


def check_tail_revisions(store, exceptions):
    if not exceptions:
        return
    evidence = next(iter(exceptions.values()))
    for day, revision in ((TAIL_DAY, evidence["daily_revision"]), (TAIL_NEXT, evidence["next_revision"])):
        if (store.info("fund_daily", day) or {}).get("revision") != revision:
            raise ValueError(f"Changed fund_daily reference on {day}")
