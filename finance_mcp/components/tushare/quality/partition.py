"""Inspect pinned quotes without repairing, dropping or rescaling suspicious prices."""

from collections import Counter
from datetime import datetime
from math import isfinite

from ..store import source

PRICE_TABLES = frozenset(
    {"hk_daily", "hk_daily_adj", "us_daily", "us_daily_adj", "us_etf_daily", "index_global"}
)
PREMARKET_INPUTS = (
    "stock_basic",
    "suspend_d",
    "stk_auction",
    "rt_min",
    "trade_cal",
    "daily",
    "stk_premarket",
)
OHLC = ("open", "high", "low", "close")


def supports_quality(dataset, day):
    if dataset == "index_global":
        return day == "static"
    return (dataset == "stk_premarket" or dataset in PRICE_TABLES) and len(day) == 8 and day.isdigit()


def _prices(frame):
    import polars as pl

    def number(field):
        if field not in frame.columns:
            return pl.lit(None, dtype=pl.Float64)
        return pl.col(field).cast(pl.Float64, strict=False)

    op, high, low, close = map(number, OHLC)
    volume = number("vol")
    complete = pl.all_horizontal([x.is_finite() for x in (op, high, low, close)]).fill_null(False)
    outside = (high < pl.max_horizontal(op, close, low)) | (low > pl.min_horizontal(op, close, high))
    # T24: a zero close can occur even when open/high/low are all missing.
    # Keep the observation so downstream returns cannot bridge a missing day.
    rules = {
        "incomplete_ohlc": ~complete,
        "outside_range": complete & outside,
        "zero_close": (close == 0) & volume.is_finite() & (volume > 0),
    }
    # Historical US files can contain a null symbol. Keep the row visible
    # without inferring a ticker (in particular, "NA" is a valid symbol).
    if frame["ts_code"].null_count() or frame["trade_date"].null_count():
        rules["missing_key"] = pl.col("ts_code").is_null() | pl.col("trade_date").is_null()
    flags = pl.concat_list([pl.when(expr).then(pl.lit(key)) for key, expr in rules.items()])
    rows = frame.with_columns(flags.list.drop_nulls().alias("quality_flags"))
    found = rows["quality_flags"]
    counts = {key: found.list.contains(key).sum() for key in rules}
    return {"flagged": (found.list.len() > 0).sum(), **counts}, rows


def _positive(value):
    return isinstance(value, (float, int)) and isfinite(value) and value > 0


def _pre_close_context(row, prior, listed, resumed, day):
    """Record co-occurring changes without assigning a cause to a missing price."""
    if row.get("pre_close") is not None:
        return None, []
    code = row["ts_code"]
    if listed.get(code, {}).get("list_date") == day:
        return "listing", []
    if code in resumed:
        return "resumption", []
    changed = [
        key
        for key in ("total_share", "float_share")
        if _positive(row.get(key)) and _positive(prior.get(key)) and row[key] != prior[key]
    ]
    return ("share_change" if changed else "unknown"), changed


def _premarket(store, day, frame, allowed, reference_as_of):
    import polars as pl

    sources = {}

    def load(name, part=day):
        if source(name) not in allowed:
            return []
        info = store.info(name, part)
        if not info or info.get("status") == "conflicted":
            return []
        with store.pinned_path(name, part, info["revision"]) as path:
            rows = pl.read_parquet(path).to_dicts()
        if any(str(row.get("trade_date", part)) != part for row in rows):
            raise ValueError(f"Unexpected trading date in {name}")
        label = "previous_" + name if part not in (day, "static") else name
        sources[label] = {"day": part, "revision": info["revision"], "observed_at": info["observed_at"]}
        if name == "rt_min_0930":
            expected = datetime.strptime(day, "%Y%m%d").strftime("%Y-%m-%d 09:30:00")
            if any(row.get("trade_time") != expected for row in rows):
                raise ValueError("Unexpected opening minute")
        return rows

    def keyed(rows):
        result = {}
        for row in rows:
            code = row.get("ts_code")
            if not code or code in result:
                raise ValueError("Missing or repeated security in premarket inputs")
            result[code] = row
        return result

    # T23: a factor table alone cannot establish which securities were listed.
    listed = keyed(
        row
        for row in load("stock_basic", "static")
        if row.get("list_date")
        and str(row["list_date"]) <= day
        and (
            str(row["delist_date"]) > day if row.get("delist_date") else row.get("list_status") in {"L", "P"}
        )
    )
    if not listed:
        raise ValueError("Missing stock roster for premarket coverage")
    events = load("suspend_d")
    resumed = {r["ts_code"] for r in events if r.get("suspend_type") == "R"}
    halted = {r["ts_code"] for r in events if r.get("suspend_type") == "S" and not r.get("suspend_timing")}
    auction = keyed(load("stk_auction"))
    daily = keyed(load("daily"))
    opening = load("rt_min_0930")
    traded = {r["ts_code"] for r in [*auction.values(), *opening, *daily.values()] if _positive(r.get("vol"))}
    absent = listed.keys() - set(frame["ts_code"])
    # A resumption or real trade overrides the suspension flag. Never excuse a
    # partial session merely because it appears somewhere in suspend_d.
    suspended = (absent & halted) - resumed - traded
    missing = absent - suspended
    quality = {
        "suspended": sorted(suspended),
        "resumed_missing": sorted(missing & resumed),
        "listing_day_missing": sorted(c for c in missing if listed[c]["list_date"] == day),
        "traded_missing": sorted(missing & traded),
        "sources": sources,
    }
    coverage = {
        "expected": len(listed) - len(suspended),
        "missing": sorted(missing),
        "unexpected": sorted(set(frame["ts_code"]) - listed.keys()),
    }

    # A reference is a separate, time-stamped cross-check, never a pre-open fill.
    def visible(*names):
        stamp = max(datetime.fromisoformat(sources[k]["observed_at"]) for k in names)
        return None if reference_as_of and stamp > reference_as_of else stamp

    # Missing resumption rows have no pre-open fields. Record only a separate
    # after-close cross-check when both source columns agree.
    references = {}
    if daily and auction and quality["resumed_missing"]:
        stamp = visible("daily", "stk_auction", "suspend_d")
        for code in quality["resumed_missing"]:
            price = daily.get(code, {}).get("pre_close")
            if (
                stamp
                and listed[code]["list_date"] != day
                and _positive(price)
                and price == auction.get(code, {}).get("pre_close")
            ):
                references[code] = {
                    "reference_pre_close": price,
                    "reference_observed_at": stamp.isoformat(),
                    "sources": ["daily.pre_close", "stk_auction.pre_close"],
                }
    quality["post_close_references"] = references
    previous, prior_shares = {}, {}
    observed = None
    if (auction and "daily" in allowed) or "stk_premarket" in allowed:
        dates = [
            r.get("pretrade_date")
            for r in load("trade_cal", "static")
            if r.get("exchange", "SSE") == "SSE" and r.get("cal_date") == day and str(r.get("is_open")) == "1"
        ]
        if len(dates) == 1 and dates[0] and dates[0] < day:
            prior_shares = keyed(load("stk_premarket", dates[0]))
            if prior_shares and not visible("previous_stk_premarket", "trade_cal"):
                prior_shares = {}
            if auction:
                previous = keyed(load("daily", dates[0]))
                if previous:
                    observed = visible("previous_daily", "stk_auction", "trade_cal")
                    if not observed:
                        previous = {}

    fields = ("pre_close", "up_limit", "down_limit")
    issues, refs, contexts, changes = [], [], [], []
    for row in frame.to_dicts():
        code = row["ts_code"]
        flags = [key for key in fields if not _positive(row.get(key))]
        issues.append(flags)
        context, changed = _pre_close_context(row, prior_shares.get(code, {}), listed, resumed, day)
        contexts.append(context)
        changes.append(changed)
        close = previous.get(code, {}).get("close")
        matches = (
            code in listed
            and listed[code]["list_date"] != day
            and code not in resumed
            and _positive(close)
            and close == auction.get(code, {}).get("pre_close")
        )
        refs.append(close if matches and row.get("pre_close") is None else None)
    quality.update(
        flagged=sum(bool(flags) for flags in issues),
        missing_fields={key: sum(key in flags for flags in issues) for key in fields},
        references=sum(v is not None for v in refs),
        pre_close_contexts=dict(Counter(k for k in contexts if k)),
    )
    rows = frame.with_columns(
        pl.Series("quality_flags", issues, dtype=pl.List(pl.String)),
        pl.Series("pre_close_context", contexts, dtype=pl.String),
        pl.Series("changed_shares", changes, dtype=pl.List(pl.String)),
        pl.Series("reference_pre_close", refs, dtype=pl.Float64),
        pl.Series(
            "reference_observed_at",
            [observed.isoformat() if observed and v is not None else None for v in refs],
            dtype=pl.String,
        ),
    )
    return coverage, quality, rows


def inspect_partition(store, dataset, day, info, frame, allowed, reference_as_of=None):
    """Evaluate the same pinned revision for both the report and the row view."""
    import polars as pl

    if frame is None:
        with store.pinned_path(dataset, day, info["revision"]) as path:
            frame = pl.read_parquet(path)
    if len(frame) != info["rows"] or not {"ts_code", "trade_date"} <= set(frame.columns):
        raise ValueError("Invalid quote partition")
    if day != "static" and not frame["trade_date"].cast(pl.String).eq(day).fill_null(False).all():
        raise ValueError("Unexpected trading date")
    if dataset == "stk_premarket":
        if frame["ts_code"].null_count():
            raise ValueError("Missing premarket symbol")
        coverage, quality, rows = _premarket(store, day, frame, allowed, reference_as_of)
        info = info | coverage
    else:
        quality, rows = _prices(frame)
    report: dict = dict(info, quality=quality)
    return report, rows


def complete(info):
    return bool(
        info
        and info.get("status") != "conflicted"
        and not info.get("excluded_rows")
        and not info.get("collapsed_rows")
        and not info.get("quality", {}).get("flagged")
        and not info.get("quality", {}).get("withheld")
        and info.get("expected") != 0
        and info.get("missing", []) == []
        and not info.get("unexpected")
    )
