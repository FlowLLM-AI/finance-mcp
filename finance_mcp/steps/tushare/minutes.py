"""Trading grids and daily minute coverage for stocks and ETFs."""

from datetime import datetime

from ...components.tushare.aliases import (
    SHANGHAI_VOLUME_DAYS,
    TAIL_CODE,
    TAIL_DAY,
    historical_codes,
    reviewed_tail,
    shanghai_volumes,
    tail_mismatch,
)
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


def minute_gaps(frame, day, freq, codes, volumes=None, exception=None):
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
        if TAIL_CODE in check and tail_mismatch(frame, day, exception):
            missing.add(TAIL_CODE)
    return sorted(missing)


def minute_codes(store, market, day, *, details=None):
    """Pin the daily universe and include its revisions in the checkpoint key."""
    codes, dependency, _ = minute_requirements(store, market, day, None, details)
    return codes, dependency


def minute_requirements(store, market, day, freq, details):
    """Use the same daily revision for the roster, retry and coverage checks."""
    if details is None:
        details = {}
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
    volumes = details.get("expected_volume", {})
    if market == "a_etf" and day == TAIL_DAY and volumes.get(TAIL_CODE) == 27000:
        next_revision = reviewed_tail(store, frame, daily.partitions[source][day], details)
        if next_revision:
            dependency += next_revision
    if freq == "15min" and day in SHANGHAI_VOLUME_DAYS:
        # Keep thousands of daily values out of the metadata and observation log.
        extra = shanghai_volumes(frame, day, codes, fund=market == "a_etf")
        volumes = volumes | extra
        details["shanghai_volume_check"] = {
            "symbols": len(extra),
            "source": source,
            "revision": daily.partitions[source][day],
        }
    return sorted(codes), dependency, volumes


def check_tail_revisions(store, exception):
    """Do not accept a tail decision that raced a daily revision."""
    for day, revision in (
        (exception["day"], exception["daily_revision"]),
        (exception["next_day"], exception["next_revision"]),
    ):
        if (store.info("fund_daily", day) or {}).get("revision") != revision:
            raise ValueError(f"Changed fund_daily reference on {day}")


def minute_coverage(store, market, dataset, day, info):
    """Recheck a full session against today's rules, including pre-migration files."""
    import pandas as pd

    # A valid digest alone missed 184801.SZ in older ETF partitions. Neither
    # the stored row count nor a previous "missing" list pins the roster.
    details = {}
    freq = dataset.rsplit("_", 1)[1]
    codes, _, volumes = minute_requirements(store, market, day, freq, details)
    with store.pinned_path(dataset, day, info["revision"]) as path:
        frame = pd.read_parquet(path)
    required = {"ts_code", "trade_time", "freq", "open", "close", "high", "low", "vol", "amount"}
    if not required.issubset(frame.columns) or len(frame) != info["rows"] or frame.ts_code.isna().any():
        raise ValueError("Invalid minute partition")
    missing = minute_gaps(frame, day, freq, codes, volumes, details.get("volume_exception"))
    unexpected = sorted(set(frame.ts_code) - set(codes))
    if exception := details.get("volume_exception"):
        check_tail_revisions(store, exception)
    # Recompute the exception from current references, even on an old partition.
    if "volume_exception" in info:
        info = {k: v for k, v in info.items() if k not in {"volume_exception", "expected_volume"}}
    return dict(info | details, expected=len(codes), missing=missing, unexpected=unexpected)


def read_batch(path, day, freq, batch, volumes=None, exception=None):
    import pandas as pd

    if not path.is_file() or path.is_symlink():
        return None
    frame = pd.read_parquet(path)
    if set(frame.ts_code) != set(batch) or minute_gaps(frame, day, freq, batch, volumes, exception):
        return None
    return frame


def complete_rows(part, day, freq, missing, volumes=None, exception=None):
    part = part[part.ts_code.isin(missing)].assign(freq=freq)
    missing = minute_gaps(part, day, freq, missing, volumes, exception)
    return part[~part.ts_code.isin(missing)], missing


def save_batch(path, frames):
    import pandas as pd

    frame = pd.concat(frames, ignore_index=True)
    atomic(path, frame.to_parquet(index=False))
    return frame
