"""Trading grids and daily minute coverage for stocks and ETFs."""

from datetime import datetime

from ...components.tushare.aliases import historical_codes
from ...utils.files import atomic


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


def valid_prices(frame, opening):
    """Require finite prices and sizes. Opening rows may lack an intraminute range."""
    values = frame[["open", "high", "low", "close", "vol", "amount"]]
    valid = (values.ge(0) & values.lt(float("inf")) & values.notna()).all(axis=1)
    bars = frame.high.ge(frame[["open", "close", "low"]].max(axis=1)) & frame.low.le(
        frame[["open", "close", "high"]].min(axis=1)
    )
    return valid & (bars | opening)


def minute_gaps(frame, day, freq, codes, volumes=None):
    expected = grid(day, freq)
    valid = valid_prices(frame, frame.trade_time.str.endswith("09:30:00"))
    valid &= frame.freq.eq(freq) & frame.trade_time.isin(expected)
    valid &= ~frame.duplicated(["ts_code", "trade_time"], keep=False)
    summary = valid.groupby(frame.ts_code).agg(["size", "sum"])
    good = summary.index[(summary["size"] == len(expected)) & (summary["sum"] == len(expected))]
    missing = set(codes) - set(good)
    if volumes and (check := volumes.keys() & set(good)):
        totals = frame.groupby("ts_code").vol.sum()
        missing.update(c for c in check if totals[c] != volumes[c])
    return sorted(missing)


def minute_codes(store, market, day, *, details=None):
    """Pin the daily universe and include its revisions in the checkpoint key."""
    source = "daily" if market == "a_stock" else "fund_daily"
    daily = store.snapshot([source], day, day)
    frame = daily.table(source, day)
    codes = {c for c in frame["ts_code"] if c.endswith((".SH", ".SZ"))}
    dependency = daily.version
    fund_symbols = None
    if market == "a_etf":
        # A fund conversion can reset list_date while earlier sessions still have trades.
        etfs = store.snapshot(["etf_basic"])
        fund_symbols = set(etfs.table("etf_basic", columns=["ts_code"])["ts_code"])
        codes.intersection_update(fund_symbols)
        dependency += etfs.version
    codes = historical_codes(
        frame, day, codes, fund=market == "a_etf", details=details, fund_symbols=fund_symbols
    )
    return sorted(codes), dependency


def minute_coverage(store, market, dataset, day, info):
    """Recheck a full session against today's rules, including pre-migration files."""
    import pandas as pd

    # A valid digest alone missed 184801.SZ in older ETF partitions. Neither
    # the stored row count nor a previous "missing" list pins the roster.
    details = {}
    codes, _ = minute_codes(store, market, day, details=details)
    freq = dataset.rsplit("_", 1)[1]
    with store.pinned_path(dataset, day, info["revision"]) as path:
        frame = pd.read_parquet(path)
    required = {"ts_code", "trade_time", "freq", "open", "close", "high", "low", "vol", "amount"}
    if not required.issubset(frame.columns) or len(frame) != info["rows"] or frame.ts_code.isna().any():
        raise ValueError("Invalid minute partition")
    missing = minute_gaps(frame, day, freq, codes, details.get("expected_volume"))
    unexpected = sorted(set(frame.ts_code) - set(codes))
    return dict(info | details, expected=len(codes), missing=missing, unexpected=unexpected)


def read_batch(path, day, freq, batch, volumes=None):
    import pandas as pd

    if not path.is_file() or path.is_symlink():
        return None
    frame = pd.read_parquet(path)
    if set(frame.ts_code) != set(batch) or minute_gaps(frame, day, freq, batch, volumes):
        return None
    return frame


def complete_rows(part, day, freq, missing, volumes=None):
    part = part[part.ts_code.isin(missing)].assign(freq=freq)
    missing = minute_gaps(part, day, freq, missing, volumes)
    return part[~part.ts_code.isin(missing)], missing


def save_batch(path, frames):
    import pandas as pd

    frame = pd.concat(frames, ignore_index=True)
    atomic(path, frame.to_parquet(index=False))
    return frame
