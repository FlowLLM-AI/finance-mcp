"""Read-only checks on complete, literal symbol grids. Never synthesize replacement bars."""

from decimal import Decimal
from math import isfinite


def daily_units(frame, day, codes, overrides):
    """Daily volumes are in lots. Dated aliases may only have a successor's daily row."""
    result = {}
    for code, date, lots in frame.select("ts_code", "trade_date", "vol").iter_rows():
        if code not in codes:
            continue
        if (
            str(date) != day
            or code in result
            or not isinstance(lots, (int, float))
            or not isfinite(lots)
            or lots < 0
        ):
            raise ValueError(f"Invalid daily volume for {code} on {day}")
        # 168666721.80 lots times 100 in binary floats adds 0.000002 phantom units.
        result[code] = float(Decimal(str(lots)) * 100)
    result.update(overrides)
    if set(result) != codes:
        raise ValueError(f"Missing daily references on {day}")
    return result


def turnover_context(frame, daily, warnings):
    """Compare affected complete sessions with literal daily codes, retaining both totals."""
    import polars as pl

    codes = {row["ts_code"] for row in warnings}
    if not codes or "amount" not in daily:
        return
    references = {}
    for code, lots, amount in (
        daily.filter(pl.col("ts_code").is_in(sorted(codes))).select("ts_code", "vol", "amount").iter_rows()
    ):
        if code in references or not all(
            isinstance(v, (float, int)) and isfinite(v) and v >= 0 for v in (lots, amount)
        ):
            references[code] = None
            continue
        references[code] = (float(Decimal(str(lots)) * 100), float(Decimal(str(amount)) * 1000))
    totals = frame[frame.ts_code.isin(codes)].groupby("ts_code")[["vol", "amount"]].sum()
    for row in warnings:
        code = row["ts_code"]
        if reference := references.get(code):
            vol, amount = totals.loc[code]
            row["session_volume_delta"] = round(float(vol) - reference[0], 6)
            row["session_amount_delta"] = round(float(amount) - reference[1], 6)


def inspect_bars(frame, dataset, expected, strict_volumes, issues):
    """Only grid-valid rows enter interval comparisons. Keep warnings separate from gaps."""
    import numpy as np

    volume = frame.vol.to_numpy(dtype=float)
    amount = frame.amount.to_numpy(dtype=float)
    gap = np.maximum(frame.low.to_numpy() * volume - amount, amount - frame.high.to_numpy() * volume)
    # T29. Retain large absolute deviations even when a high turnover dilutes the percentage.
    reasons = {
        "zero_mismatch": (volume == 0) != (amount == 0),
        "relative": (volume > 0) & (amount > 0) & (gap > 100.000001) & (gap > amount * 0.01),
        "over_10k": gap > 10_000.000001,
        "over_1m": gap > 1_000_000.000001,
    }
    flagged = np.logical_or.reduce(list(reasons.values()))
    for i in np.flatnonzero(flagged):
        row = frame.iloc[i]
        issues.append(
            {
                "kind": "turnover",
                "reasons": [key for key, mask in reasons.items() if mask[i]],
                "dataset": dataset,
                "ts_code": row.ts_code,
                "trade_time": row.trade_time,
                "low": float(row.low),
                "high": float(row.high),
                "vol": float(volume[i]),
                "amount": float(amount[i]),
                "outside": round(max(float(gap[i]), 0), 6),
                "implied_price": float(amount[i] / volume[i]) if volume[i] else None,
                "direction": "below"
                if amount[i] < row.low * volume[i]
                else "above"
                if amount[i] > row.high * volume[i]
                else "inside",
                "flat_price": bool(row.low == row.high),
            }
        )

    if expected is None:
        return
    totals = frame.groupby("ts_code", sort=True).vol.sum()
    for code, actual in totals.items():
        delta = abs(actual - expected[code])
        if (code in strict_volumes and delta) or (delta > 50 and delta > expected[code] * 0.01):
            issues.append(
                {
                    "kind": "strict_volume" if code in strict_volumes else "daily_volume",
                    "dataset": dataset,
                    "ts_code": code,
                    "expected": expected[code],
                    "actual": float(actual),
                    "strict": code in strict_volumes,
                }
            )


def intervals(frame, step, window, times):
    """Aggregate volumes only. Grid validation precedes this call, including duplicate rejection."""
    # T30. Keep 09:30 separate. Both sessions contain an integral number of windows.
    ends = [times[0]] + [end for end in times[1:] for _ in range(window // step)]
    mapping = dict(zip(sorted(frame.trade_time.unique()), ends, strict=True))
    end = frame.trade_time.map(mapping).rename("end")
    grouped = frame.vol.groupby([frame.ts_code, end]).sum()
    return grouped.unstack("end").reindex(columns=times)


def compare_intervals(by_step, market, issues):
    """Compare each available pair, including disagreement masked by equal daily totals."""
    import numpy as np

    for small, large, window in ((1, 5, 5), (1, 15, 15), (5, 15, 15)):
        if small not in by_step or large not in by_step:
            continue
        a, b = by_step[small][window].align(by_step[large][window], join="inner", axis=0)
        left, right = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
        delta = np.abs(left - right)
        one_zero = (left == 0) != (right == 0)
        hit = one_zero | ((delta > 50) & (delta > np.maximum(left, right) * 0.01))
        for i, j in zip(*np.nonzero(hit), strict=True):
            issues.append(
                {
                    "kind": "interval_volume",
                    "market": market,
                    "ts_code": a.index[i],
                    "trade_time": a.columns[j],
                    "minutes": [small, large],
                    "volumes": [float(left[i, j]), float(right[i, j])],
                }
            )

    # A common outage can affect all frequencies equally. Flag the exchange, not every security.
    if 15 in by_step:
        bars = by_step[15][15]
        for exchange in (".SH", ".SZ"):
            group = bars.loc[bars.index.str.endswith(exchange) & (bars.sum(axis=1) > 0)]
            if len(group) < 20:
                continue
            for end, count in group.iloc[:, 1:].eq(0).sum().items():
                if count >= len(group) * 0.9:
                    issues.append(
                        {
                            "kind": "mass_zero",
                            "market": market,
                            "exchange": exchange[1:],
                            "trade_time": end,
                            "zeros": int(count),
                            "active": len(group),
                        }
                    )


def compare_feeds(history, live, day):
    """Compare only complete literal code/time pairs. Keep 09:30 as its own bar."""
    import polars as pl

    from .minutes import SLOTS, minute_gaps

    if history.ts_code.isna().any():
        raise ValueError("Missing historical minute symbol")
    codes = set(history.ts_code)
    invalid = set(minute_gaps(history, day, "1min", codes))
    valid = codes - invalid
    local = set(live.ts_code)
    shared = valid & local
    keys = ["ts_code", "trade_time"]
    values = ["open", "high", "low", "close", "vol", "amount"]

    def select(frame):
        return pl.from_pandas(frame.loc[frame.ts_code.isin(shared), keys + values])

    pairs = select(history).join(select(live), on=keys, how="inner", suffix="_live")
    if pairs.height != len(shared) * len(SLOTS):
        raise ValueError("Incomplete live/history join")

    def delta(field):
        return pl.col(field).cast(pl.Float64) - pl.col(field + "_live").cast(pl.Float64)

    different = pairs.select(
        [(delta(field).abs() > (0.005 if field == "amount" else 1e-7)).sum().alias(field) for field in values]
    ).row(0, named=True)
    # Sum before rounding so sub-cent differences do not disappear minute by minute.
    totals = pairs.group_by("ts_code").agg(
        delta("vol").sum().alias("volume_delta"),
        (delta("amount").sum() * 100).round(5).alias("cents_delta"),
    )
    mismatches = totals.filter((pl.col("volume_delta").abs() > 1e-6) | (pl.col("cents_delta").abs() > 1))
    return {
        "symbols": len(shared),
        "rows": pairs.height,
        "history_only": sorted(valid - local),
        "live_only": sorted(local - codes),
        "invalid_history": sorted(invalid),
        "different_rows": different,
        "daily_mismatches": mismatches.height,
    }, mismatches.sort("ts_code").to_dicts()
