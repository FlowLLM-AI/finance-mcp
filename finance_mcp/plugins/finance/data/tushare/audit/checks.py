"""Additional local checks. Never request new quotes or select a winning duplicate."""

import json
from datetime import datetime

import polars as pl

from finance_mcp.core.files import lock_directory, read
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

from ..collection.roster import backfill_summary
from ..quality.intraday import compare_feeds, daily_units, inspect_bars, turnover_context
from ..quality.listings import historical_etf_symbols
from ..quality.minutes import minute_gaps, minute_requirements, slots
from ..quality.partition import PREMARKET_INPUTS, inspect_partition
from ..quality.prices import OHLC, PRICE_INPUTS, inspect_prices
from ..query.live import live_view
from ..query.views import US_TABLES as US_TABLES
from ..store import digest


def _recovered_open(store, day, report):
    """A replay can explain missing raw evidence but must never supply a pre-open field."""
    universe = store.state("rt_min", day) / "universe.json"
    before = digest(universe)
    codes = read(universe, [])
    if not before or not codes or len(codes) != len(set(codes)):
        return False
    trace = {"revisions": {}, "amount_types": {}}
    info, rows = live_view(store, "rt_min", day, ["0930"], audit=trace)
    if (
        not info
        or info.get("listing_conflicts")
        or info["missing"]
        or rows is None
        or "rt_min_0930" in trace["revisions"]
        or digest(universe) != before
    ):
        return False
    stamp = datetime.strptime(day, "%Y%m%d").strftime("%Y-%m-%d 09:30:00")
    if rows["trade_time"].null_count() or not rows["trade_time"].eq(stamp).all():
        return False
    report["revisions"].update(trace["revisions"])
    report["partitions"]["rt_min_0930"] = {
        "raw_rows": 0,
        "repaired_rows": rows.height,
        "universe_sha256": before,
    }
    return True


def premarket(store, day, report):
    name = "stk_premarket"
    info = store.info(name, day)
    if not info or info.get("status"):
        raise ValueError("No usable premarket partition")
    report["revisions"][name] = info["revision"]
    summary, frame = inspect_partition(store, name, day, info, None, set(PREMARKET_INPUTS))
    if frame["ts_code"].is_duplicated().any():
        raise ValueError("Repeated premarket symbol")
    quality = summary["quality"]
    report["quality"] = quality
    for code in summary["listing_conflicts"]:
        report["issues"].append({"kind": "listing_conflict", "dataset": name, "ts_code": code})
    report["partitions"][name] = {"rows": frame.height, "expected": summary["expected"]}
    sources = quality["sources"]
    for ref in ("daily", "suspend_d", "stk_auction", "rt_min_0930"):
        if ref not in sources:
            recovered = ref == "rt_min_0930" and _recovered_open(store, day, report)
            report["issues"].append(
                {"kind": "recovered_open" if recovered else "missing_reference", "dataset": ref}
            )
    for key in ("missing", "unexpected"):
        for code in summary[key]:
            flags = [
                label
                for label in ("resumed_missing", "listing_day_missing", "traded_missing")
                if code in quality[label]
            ]
            report["issues"].append(
                {"kind": "premarket_" + key, "dataset": name, "ts_code": code, "reasons": flags}
            )
    for symbol, flags, context, changes in frame.select(
        "ts_code", "quality_flags", "pre_close_context", "changed_shares"
    ).iter_rows():
        if flags:
            report["issues"].append(
                {
                    "kind": "premarket_fields",
                    "dataset": name,
                    "ts_code": symbol,
                    "fields": flags,
                    "pre_close_context": context,
                    "changed_shares": changes,
                }
            )
    for ref, meta in sources.items():
        dataset = ref.removeprefix("previous_")
        if (store.info(dataset, meta["day"]) or {}).get("revision") != meta["revision"]:
            report["issues"].append({"kind": "changed_during_audit", "dataset": ref})


def _price_review(store, day, name, info, frame, report):
    quality, rows = inspect_prices(store, name, day, info, frame, set(PRICE_INPUTS.get(name, ())))
    report.setdefault("price_quality", {})[name] = quality
    for key, meta in quality.get("sources", {}).items():
        if report["revisions"].setdefault(key, meta["revision"]) != meta["revision"]:
            raise ValueError(f"Changed price input {key}")
    if quality["flagged"]:
        report["issues"].append(
            {
                "kind": "price_review",
                "dataset": name,
                "review": quality["flagged"] - quality.get("advisory", 0),
                "advisory": quality.get("advisory", 0),
            }
        )
    if quality.get("cross_table_close"):
        for code in rows.filter(pl.col("quality_flags").list.contains("cross_table_close"))["ts_code"]:
            report["issues"].append({"kind": "cross_table_close", "dataset": name, "ts_code": code})


def hk_quotes(store, day, name, report):
    info = store.info(name, day)
    if not info or info.get("status"):
        raise ValueError("No usable Hong Kong partition")
    if report["revisions"].setdefault(name, info["revision"]) != info["revision"]:
        raise ValueError(f"Changed price input {name}")
    with store.pinned_path(name, day, info["revision"]) as path:
        frame = pl.read_parquet(path)
    if (
        not len(frame)
        or len(frame) != info["rows"]
        or frame["ts_code"].null_count()
        or frame["ts_code"].is_duplicated().any()
        or not frame["trade_date"].cast(pl.String).eq(day).fill_null(False).all()
    ):
        raise ValueError("Invalid Hong Kong partition")
    report["partitions"][name] = {"rows": len(frame)}
    _price_review(store, day, name, info, frame, report)


def us_quotes(store, day, name, report, previous=()):
    # Only this explicit inspection can see every conflicting row. User reads stay protected.
    info = store.info(name, day)
    if not info or info.get("status") not in (None, "conflicted"):
        raise ValueError("No usable US partition")
    if report["revisions"].setdefault(name, info["revision"]) != info["revision"]:
        raise ValueError(f"Changed price input {name}")
    with store.pinned_path(name, day, info["revision"]) as path:
        frame = pl.read_parquet(path)
    keys = list(API_REGISTRY[name].sort_fields)
    if (
        not frame.height
        or frame.height != info["rows"]
        or any(frame[k].null_count() for k in keys)
        or not frame["trade_date"].cast(pl.String).eq(day).all()
    ):
        raise ValueError("Invalid US keys, date or row count")
    if name != "us_adjfactor" and set(OHLC) <= set(frame.columns):
        _price_review(store, day, name, info, frame, report)
    # A vanished symbol is not evidence that the supplier fixed the conflicting values.
    watched = {
        tuple(row[k] for k in keys)
        for row in previous
        if row["dataset"] == name and row["kind"].startswith("us_")
    }
    if watched:
        watched.difference_update(frame.select(keys).iter_rows())
        for key in sorted(watched):
            report["issues"].append(
                {"kind": "us_missing_key", "dataset": name, **dict(zip(keys, key, strict=True))}
            )
    repeated = frame.filter(frame.select(keys).is_duplicated())
    groups = repeated.partition_by(keys)
    report["partitions"][name] = {"rows": frame.height, "duplicate_keys": len(groups)}
    for group in groups:
        identity = group.select(keys).row(0, named=True)
        different = [k for k in group.columns if group[k].n_unique() > 1]
        conflicts = [k for k in different if group[k].drop_nulls().n_unique() > 1]
        issue = {
            "kind": "us_conflict" if conflicts else "us_complementary" if different else "us_duplicate",
            "dataset": name,
            **identity,
            "rows": group.height,
            "fields": different,
            "conflicting_fields": conflicts,
            "values": {k: group[k].to_list() for k in different},
        }
        report["issues"].append(issue)
    if info.get("status") == "conflicted" and not groups:
        report["issues"].append({"kind": "conflict_metadata", "dataset": name})


def live_minutes(store, day, api, report, history=None):
    universe = store.state(api, day) / "universe.json"
    before = digest(universe)
    codes = read(universe, [])
    if not before or not codes or len(codes) != len(set(codes)):
        raise ValueError("Missing or repeated live symbols")
    expected = set(codes)
    trace = {"amount_types": {}, "revisions": report["revisions"]}
    info, bars = live_view(store, api, day, slots(1), audit=trace)
    if info is None or bars is None or digest(universe) != before:
        raise ValueError("Missing live bars or changed universe")
    if not {"open", "high", "low", "close", "freq", "vol", "amount", "trade_time"} <= set(bars.columns):
        raise ValueError("Missing live bar fields")
    report["partitions"][api] = {
        "rows": bars.height,
        "expected": info["expected"],
        "universe_sha256": before,
        "amount_types": trace["amount_types"],
    }
    report.setdefault("live_coverage", {})[api] = {
        "expected": info["expected"],
        "raw_rows": trace["raw_rows"],
        "raw_missing_slots": trace["raw_missing_slots"],
        "repaired_rows": bars.height - trace["raw_rows"],
        "missing_rows": info["expected"] - bars.height,
    }
    for code in info.get("listing_conflicts", []):
        report["issues"].append({"kind": "listing_conflict", "dataset": api, "ts_code": code})
    # Timestamps and slots must agree, even if a swap would leave the whole grid complete.
    stamps = (
        datetime.strptime(day, "%Y%m%d").strftime("%Y-%m-%d ")
        + pl.col("slot").str.slice(0, 2)
        + ":"
        + pl.col("slot").str.slice(2, 2)
        + ":00"
    )
    if bars["trade_time"].null_count() or bars.filter(pl.col("trade_time") != stamps).height:
        raise ValueError("Live timestamps do not match the scheduled slots")
    data = bars.to_pandas()
    bad = set(minute_gaps(data, day, "1min", expected))
    if bad:
        missing = set(slots(1))
        actual = bars.filter(pl.col("ts_code").is_in(bad)).group_by("ts_code").agg(pl.col("slot"))
        present = dict(actual.iter_rows())
        for code in sorted(bad):
            report["issues"].append(
                {
                    "kind": "live_grid",
                    "dataset": api,
                    "ts_code": code,
                    "missing": sorted(missing - set(present.get(code, ()))),
                }
            )
        data = data[~data.ts_code.isin(bad)]
    warnings = []
    inspect_bars(data, api, None, {}, warnings)
    report["issues"].extend(warnings)
    fund = api == "rt_etf_min"
    name = "fund_daily" if fund else "daily"
    meta = store.info(name, day)
    if not meta or meta.get("status"):
        raise ValueError(f"Missing daily reference {name}")
    refs = {name: meta["revision"]}
    references = {}
    roster, _, strict = minute_requirements(
        store, "a_etf" if fund else "a_stock", day, "1min", {}, references=references
    )
    if references[name, day] != refs[name]:
        raise ValueError(f"Changed daily reference {name}")
    if fund:
        refs["etf_basic"] = references["etf_basic", "static"]
    report["revisions"].update(refs)
    if not roster:
        raise ValueError("Empty daily roster")
    daily = store.snapshot([name], day, day).table(name, day)
    turnover_context(data, daily, warnings)
    units = daily_units(daily, day, set(roster), strict)
    totals = data.groupby("ts_code").vol.sum()
    for code, volume in units.items():
        if code in bad or (not volume and code not in expected):
            continue
        if code not in expected:
            report["issues"].append({"kind": "live_missing_code", "dataset": api, "ts_code": code})
        elif abs(volume - totals[code]) > 0.000001:
            report["issues"].append(
                {
                    "kind": "live_daily_volume",
                    "dataset": api,
                    "ts_code": code,
                    "expected": volume,
                    "actual": float(totals[code]),
                }
            )
    if history is not None:
        name = "etf_mins_1min" if fund else "stk_mins_1min"
        revision = history["revisions"].get(name)
        if (
            not revision
            or name not in history["partitions"]
            or history["day"] != day
            or any(history["revisions"].get(ref) != refs[ref] for ref in refs)
        ):
            raise ValueError(f"Missing or inconsistent history reference for {name}")
        report["revisions"][name] = revision
        with store.pinned_path(name, day, revision) as path:
            recorded = pl.read_parquet(path).to_pandas()
        summary, mismatches = compare_feeds(recorded, data, day)
        report.setdefault("feed_comparison", {})[api] = summary
        for row in mismatches:
            report["issues"].append({"kind": "feed_daily_totals", "dataset": api, **row})


def fund_roster_review(store, days):
    """Revisit dated trades when the directory grows after a live universe was frozen."""
    codes, directory = historical_etf_symbols(store)
    revision = directory.partitions["etf_basic"]["static"]
    gaps = {}
    for day in days:
        path = store.state("rt_etf_min", day) / "universe.json"
        before = digest(path)
        if not before:
            continue
        fixed = read(path)
        if not fixed or len(fixed) != len(set(fixed)):
            raise ValueError(f"Invalid live fund roster on {day}")
        snapshot = store.snapshot(["fund_daily"], day, day)
        frame = snapshot.table("fund_daily", day)
        active = set(frame.filter(pl.col("vol") > 0)["ts_code"])
        missing = sorted((active & codes) - set(fixed))
        daily_revision = snapshot.partitions["fund_daily"][day]
        if digest(path) != before or (store.info("fund_daily", day) or {}).get("revision") != daily_revision:
            raise ValueError(f"Changed fund inputs on {day}")
        if missing:
            gaps[day] = {
                "outside_live_roster": missing,
                "universe_sha256": before,
                "daily_revision": daily_revision,
            }
    if (store.info("etf_basic") or {}).get("revision") != revision:
        raise ValueError("Changed ETF directory during review")
    return {
        "directory_revision": revision,
        "sessions": gaps,
        "symbol_days": sum(len(r["outside_live_roster"]) for r in gaps.values()),
    }


def history_backfill(store, now):
    """Show the last result per historical frequency, separately from current sessions."""
    log = store.checked(".observations", now.strftime("%Y-%m-%d") + ".jsonl")
    if not log.exists():
        return {}
    latest = {}
    with lock_directory(log.parent), log.open(encoding="utf-8") as stream:
        for line in stream:
            if '"backfill"' in line:
                event = json.loads(line)
                if stage := event.get("backfill"):
                    latest[stage, event["dataset"], event["day"]] = event
    return backfill_summary(latest.values()) if latest else {}


def us_refreshes(store, now):
    """Check the last result per target, including failures that left the old files intact."""
    log = store.checked(".observations", now.strftime("%Y-%m-%d") + ".jsonl")
    if not log.exists():
        return {}
    pending = {}
    # A writer may still be appending the final JSON line.
    with lock_directory(log.parent), log.open(encoding="utf-8") as stream:
        for line in stream:
            if '"us_basic"' not in line and '"us_fina_indicator"' not in line:
                continue
            event = json.loads(line)
            name = event.get("dataset")
            if name not in ("us_basic", "us_fina_indicator"):
                continue
            if name == "us_basic":
                if event["day"].startswith("static-"):
                    continue
                symbol = "static"
            else:
                symbol = event.get("ts_code") or event["day"]
            key = (name, symbol)
            revision = event.get("fiscal_year_revision") if event.get("changed") else None
            if event.get("error") or event.get("retained_keys") or revision:
                pending[key] = {
                    "dataset": name,
                    "partition": symbol,
                    "error": event.get("error"),
                    "retained": len(event.get("retained_keys", [])),
                }
                if revision:
                    pending[key]["fiscal_year_revision"] = revision
                if changes := event.get("symbol_changes"):
                    pending[key]["symbol_changes"] = changes
            elif event.get("revision") and not pending.get(key, {}).get("fiscal_year_revision"):
                pending.pop(key, None)
    if not pending:
        return {}
    return {
        "failed": sum(bool(r["error"]) for r in pending.values()),
        "retained_keys": sum(r["retained"] for r in pending.values()),
        "partitions": list(pending.values()),
    }
