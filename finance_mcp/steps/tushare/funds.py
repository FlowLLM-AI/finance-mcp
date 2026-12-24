"""Read-only closing references for the reviewed Shenzhen fund session (T34)."""

from datetime import datetime
from math import isfinite

from ...components.tushare.aliases import TAIL_DAY, TAIL_NEXT
from ...components.tushare.intraday import inspect_bars
from ...components.tushare.store import SHANGHAI
from .minutes import minute_gaps

# Two funds had no next-session quote. Check the first subsequent
# observation in order, without skipping a disagreeing previous close.
FOLLOWING = (TAIL_NEXT, "20200227", "20200228")


def _cutoff(bars, units, amount, close):
    """Distinguish a matching minute boundary from a possible split within 14:49."""
    split = bars.trade_time.searchsorted("2020-02-25 14:49:00")
    early = bars.iloc[:split]
    bar = bars.iloc[split]
    left = units - early.vol.sum()
    money = amount - early.amount.sum()
    if left == 0 and early.close.iloc[-1] == close and abs(money) <= 1.000001:
        return "through_1448"
    if left == bar.vol and bar.close == close and abs(money - bar.amount) <= 1.000001:
        return "through_1449"

    def inside(volume, value):
        return bar.low * volume - 1 <= value <= bar.high * volume + 1

    if (
        0 < left < bar.vol
        and bar.low <= close <= bar.high
        and inside(left, money)
        and inside(bar.vol - left, bar.amount - money)
    ):
        return "within_1449"
    return "unconfirmed"


def _intervals_match(minutes, longer, field, tolerance=0.0):
    # Keep the opening print separate. Both half days have 120 regular minutes.
    step = 240 // (len(longer) - 1)
    small, large = minutes[field].to_numpy(), longer[field].to_numpy()
    totals = small[1:].reshape(-1, step).sum(axis=1)
    return abs(small[0] - large[0]) <= tolerance and (abs(totals - large[1:]) <= tolerance).all()


def fund_close(store, reference_as_of=None):
    """Only attach estimates to observed rows. A disputed daily row stays disputed."""
    import pandas as pd
    import polars as pl

    sources = {}

    def load(name, part=TAIL_DAY):
        info = store.info(name, part)
        if not info or info.get("status") or info.get("missing") or info.get("unexpected"):
            raise ValueError(f"Missing or disputed fund input {name}/{part}")
        with store.pinned_path(name, part, info["revision"]) as path:
            frame = pd.read_parquet(path)
        if len(frame) != info["rows"] or frame.ts_code.isna().any():
            raise ValueError("Invalid fund partition")
        sources[f"{name}/{part}"] = {k: info[k] for k in ("revision", "observed_at")}
        if name == "fund_daily" and (
            not frame.trade_date.astype(str).eq(part).all() or frame.ts_code.duplicated().any()
        ):
            raise ValueError("Invalid daily fund key")
        return info, frame

    info, raw = load("fund_daily")
    daily = raw.set_index("ts_code")
    streams = {}
    flagged = set()
    previous = {}
    for part in FOLLOWING:
        _, frame = load("fund_daily", part)
        for code, value in zip(frame.ts_code, frame.pre_close, strict=True):
            previous.setdefault(code, (part, value))
    for step in (1, 5, 15):
        freq = f"{step}min"
        name = "etf_mins_" + freq
        meta, bars = load(name)
        symbols = set(bars.ts_code)
        if (
            not symbols
            or meta.get("expected", len(symbols)) != len(symbols)
            or minute_gaps(bars, TAIL_DAY, freq, symbols)
        ):
            raise ValueError("Incomplete fund minute grid")
        warnings = []
        inspect_bars(bars, name, None, {}, warnings)
        flagged.update(r["ts_code"] for r in warnings)
        streams[step] = dict(iter(bars.sort_values("trade_time").groupby("ts_code")))
    if set(streams[1]) != set(streams[5]) or set(streams[1]) != set(streams[15]):
        raise ValueError("Mismatched fund minute rosters")
    observed = max(datetime.fromisoformat(x["observed_at"]) for x in sources.values())
    visible = reference_as_of is None or observed <= reference_as_of
    records = []
    for code in raw.ts_code:
        result = {
            "quality_flags": [],
            "cutoff_evidence": None,
            "reference_close": None,
            "reference_vol": None,
            "reference_amount": None,
            "reference_observed_at": None,
            "next_trade_date": None,
        }
        records.append(result)
        if not code.endswith(".SZ") or code not in streams[1] or not visible:
            continue
        quote = daily.loc[code]
        bars = streams[1][code]
        volume = bars.vol.sum()
        units = round(quote.vol * 100, 6)
        close = bars.close.iloc[-1]
        if not isfinite(units) or units < 0 or volume < units or (volume == units and close == quote.close):
            continue
        flags = []
        if volume > units:
            flags.append("daily_volume_short")
        if close != quote.close:
            flags.append("daily_close_mismatch")
        result["quality_flags"] = flags
        amount = bars.amount.sum()
        evidence = _cutoff(bars, units, quote.amount * 1000, quote.close)
        result["cutoff_evidence"] = evidence
        later, price = previous.get(code, (None, None))
        others = [streams[step][code] for step in (5, 15)]
        if (
            not later
            or price != close
            or close <= 0
            or any(x.close.iloc[-1] != close or not _intervals_match(bars, x, "vol") for x in others)
        ):
            flags.append("unconfirmed_close_or_volume")
            continue
        result.update(
            reference_close=float(close),
            reference_vol=float(volume) / 100,
            reference_observed_at=observed.astimezone(SHANGHAI).isoformat(),
            next_trade_date=later,
        )
        # Keep the one-minute sum in the daily table's thousand-CNY unit.
        # A price/turnover warning never justifies editing an individual bar.
        if (
            evidence == "unconfirmed"
            or code in flagged
            or any(
                abs(x.amount.sum() - amount) > 0.100001 or not _intervals_match(bars, x, "amount", 0.030001)
                for x in others
            )
        ):
            flags.append("unconfirmed_amount")
        else:
            result["reference_amount"] = round(float(amount) / 1000, 5)
    for key, meta in sources.items():
        if (store.info(*key.split("/")) or {}).get("revision") != meta["revision"]:
            raise ValueError("Changed fund reference during review")
    quality = {
        "sources": sources,
        "flagged": sum(bool(r["quality_flags"]) for r in records),
        "daily_volume_short": sum("daily_volume_short" in r["quality_flags"] for r in records),
        "daily_close_mismatch": sum("daily_close_mismatch" in r["quality_flags"] for r in records),
        "references": sum(r["reference_close"] is not None for r in records),
        "amount_references": sum(r["reference_amount"] is not None for r in records),
        "withheld": not visible,
    }
    rows = pl.from_pandas(raw).hstack(pl.from_dicts(records, infer_schema_length=None))
    return dict(info, view="quality", quality=quality), rows
