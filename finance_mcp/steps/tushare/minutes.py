"""Trading grids and daily minute coverage for stocks and ETFs."""

from datetime import datetime


def slots(step):
    return [
        f"{m // 60:02d}{m % 60:02d}"
        for m in (570, *range(570 + step, 691, step), *range(780 + step, 901, step))
    ]


def grid(day, freq):
    if freq not in {"1min", "5min", "15min"}:
        raise ValueError("Unsupported minute frequency")
    date = datetime.strptime(day, "%Y%m%d").date()
    return {f"{date} {s[:2]}:{s[2:]}:00" for s in slots(int(freq.removesuffix("min")))}


def minute_gaps(frame, day, freq, codes):
    expected = grid(day, freq)
    values = frame[["open", "high", "low", "close", "vol", "amount"]]
    valid = (values.ge(0) & values.lt(float("inf")) & values.notna()).all(axis=1)
    bars = frame.high.ge(frame[["open", "close", "low"]].max(axis=1)) & frame.low.le(
        frame[["open", "close", "high"]].min(axis=1)
    )
    valid &= (
        (bars | frame.trade_time.str.endswith("09:30:00"))
        & frame.freq.eq(freq)
        & frame.trade_time.isin(expected)
    )
    valid &= ~frame.duplicated(["ts_code", "trade_time"], keep=False)
    summary = valid.groupby(frame.ts_code).agg(["size", "sum"])
    good = summary.index[(summary["size"] == len(expected)) & (summary["sum"] == len(expected))]
    return sorted(set(codes) - set(good))
