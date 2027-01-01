"""Inspect local minute, premarket and US partitions without starting the service or calling Tushare."""

from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from polars.exceptions import PolarsError

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import lock_directory, read

from ..collection.schedule import calendar, trading_days
from ..quality.intraday import (
    compare_intervals,
    daily_units,
    inspect_bars,
    intervals,
    turnover_context,
)
from ..quality.minutes import grid, minute_gaps, minute_requirements, valid_prices
from ..quality.tails import check_tail_revisions, tail_mismatches
from ..store import digest, source
from .checks import (
    US_TABLES,
    fund_roster_review,
    history_backfill,
    hk_quotes,
    live_minutes,
    premarket,
    us_quotes,
    us_refreshes,
)
from .reports import finish_run, save_report


def _version(store, name, day):
    info = store.info(name, day)
    if not info:
        raise FileNotFoundError(f"Missing {name}/{day}")
    if info.get("status") or not info.get("revision") or digest(store.file(name, day)) != info["revision"]:
        raise ValueError(f"Invalid revision or status for {name}/{day}")
    return info


def _check_grid(frame, day, freq, codes, name, issues):
    if frame.ts_code.isna().any():
        raise ValueError("Missing minute symbol")
    present = set(frame.ts_code)
    for kind, symbols in (("missing_code", codes - present), ("unexpected_code", present - codes)):
        for code in sorted(symbols):
            issues.append({"kind": kind, "dataset": name, "ts_code": code})
    invalid = set(minute_gaps(frame, day, freq, codes)) & present
    if invalid:
        expected = grid(day, freq)
        for code, part in frame[frame.ts_code.isin(invalid)].groupby("ts_code"):
            counts = Counter(part.trade_time)
            good = valid_prices(part, part.trade_time.str.endswith("09:30:00")) & part.freq.eq(freq)
            issues.append(
                {
                    "kind": "invalid_grid",
                    "dataset": name,
                    "ts_code": code,
                    "missing": sorted(expected - counts.keys()),
                    "duplicate": sorted(str(k) for k, v in counts.items() if v > 1),
                    "unexpected": sorted(str(k) for k in counts.keys() - expected),
                    "invalid": sorted(str(k) for k in part.loc[~good, "trade_time"]),
                }
            )
    return (codes & present) - invalid


def _partition(store, day, name, step, codes, volumes, strict, report, daily):
    import pandas as pd

    issues = report["issues"]
    info = _version(store, name, day)
    report["revisions"][name] = info["revision"]
    with store.pinned_path(name, day, info["revision"]) as p:
        frame = pd.read_parquet(p)
    if len(frame) != info["rows"] or not {
        "ts_code",
        "trade_time",
        "freq",
        "open",
        "high",
        "low",
        "close",
        "vol",
        "amount",
    }.issubset(frame):
        raise ValueError("Invalid minute schema or row count")
    if info.get("missing") or info.get("unexpected"):
        issues.append(
            {
                "kind": "marked_gap",
                "dataset": name,
                "missing": info.get("missing", []),
                "unexpected": info.get("unexpected", []),
            }
        )
    good = _check_grid(frame, day, f"{step}min", codes, name, issues)
    report["partitions"][name] = {"expected": len(codes), "valid_grid": len(good), "rows": len(frame)}
    if not good:
        return None
    if len(good) != frame.ts_code.nunique():
        frame = frame[frame.ts_code.isin(good)]
    roster = report["rosters"][name.split("_", 1)[0]]
    for code in sorted(tail_mismatches(frame, day, roster.get("volume_exceptions"))):
        issues.append({"kind": "tail_mismatch", "dataset": name, "ts_code": code})
    start = len(issues)
    inspect_bars(frame, name, volumes, strict, issues)
    turnover_context(frame, daily, [r for r in issues[start:] if r["kind"] == "turnover"])
    return {
        window: intervals(frame, step, window, sorted(grid(day, f"{window}min")))
        for window in (5, 15)
        if step <= window
    }


def _market(store, prefix, day, report):
    fund = prefix == "etf"
    market = "a_etf" if fund else "a_stock"
    daily = "fund_daily" if fund else "daily"
    revisions = report["revisions"]
    revisions[daily] = _version(store, daily, day)["revision"]
    details, references = {}, {}
    roster, _, strict15 = minute_requirements(store, market, day, "15min", details, references=references)
    if references[daily, day] != revisions[daily]:
        raise ValueError(f"Changed daily reference {daily}")
    if fund:
        revisions["etf_basic"] = references["etf_basic", "static"]
    if not roster:
        raise ValueError("Empty reference roster")
    codes = set(roster)
    frame = store.snapshot([daily], day, day).table(daily, day)
    exact = details.get("expected_volume", {})
    volumes = daily_units(frame, day, codes, exact)
    report["rosters"][prefix] = details
    exceptions = details.get("volume_exceptions", {})
    for code, exception in exceptions.items():
        report["issues"].append({"kind": "volume_exception", "dataset": daily, "ts_code": code, **exception})
    by_step = {}
    for step in (1, 5, 15):
        name = f"{prefix}_mins_{step}min"
        marker = store.checked(".pending", day, source(name))
        if marker.exists() and (
            not fund or f"{step}min" in (read(marker) or {}).get("missing_only", [f"{step}min"])
        ):
            report["issues"].append({"kind": "pending", "dataset": name})
        try:
            table = _partition(
                store, day, name, step, codes, volumes, strict15 if step == 15 else exact, report, frame
            )
            if table is not None:
                by_step[step] = table
        except (OSError, ValueError, KeyError, TypeError, PolarsError) as exc:
            report["issues"].append({"kind": "unavailable", "dataset": name, "error": str(exc)})
    compare_intervals(by_step, prefix, report["issues"])
    check_tail_revisions(store, exceptions)


ERRORS = (OSError, ValueError, KeyError, TypeError, PolarsError)


def audit_day(store, day, scope="minutes", *, previous=(), history=None):
    if len(day) != 8 or not day.isascii() or not day.isdigit():
        raise ValueError("Expected YYYYMMDD")
    datetime.strptime(day, "%Y%m%d")
    report: dict = {"day": day, "revisions": {}, "partitions": {}, "rosters": {}, "issues": []}
    issues = report["issues"]
    if scope == "minutes":
        jobs = [(k, _market, (store, k, day, report)) for k in ("stk", "etf")]
    elif scope == "live":
        jobs = [(k, live_minutes, (store, day, k, report, history)) for k in ("rt_min", "rt_etf_min")]
    elif scope == "premarket":
        jobs = [("stk_premarket", premarket, (store, day, report))]
    elif scope == "hk":
        jobs = [(k, hk_quotes, (store, day, k, report)) for k in ("hk_daily", "hk_daily_adj")]
    elif scope == "us":
        jobs = [(k, us_quotes, (store, day, k, report, previous)) for k in US_TABLES]
    else:
        raise ValueError("Unknown audit scope")
    for name, check, args in jobs:
        try:
            check(*args)
        except ERRORS as exc:
            issues.append(
                {
                    "kind": "reference_error" if scope == "minutes" else "unavailable",
                    "dataset": name,
                    "error": str(exc),
                }
            )
    for name, v in report["revisions"].items():
        key = "static" if name == "etf_basic" else day
        try:
            current = (store.info(name, key) or {}).get("revision")
        except ERRORS:
            current = None
        if current != v:
            issues.append({"kind": "changed_during_audit", "dataset": name})
    if scope == "live" and "feed_comparison" in report:
        # Never report deltas for a pair that changed while we were reading it.
        for row in issues:
            if row["kind"] == "changed_during_audit":
                dataset = row["dataset"]
                fund = dataset.startswith(("etf_", "fund_", "rt_etf_"))
                report["feed_comparison"].pop("rt_etf_min" if fund else "rt_min", None)
        issues[:] = [
            row
            for row in issues
            if row["kind"] != "feed_daily_totals" or row["dataset"] in report["feed_comparison"]
        ]
    counts = Counter(row["kind"] for row in issues)
    alerts = {
        "daily_volume",
        "volume_exception",
        "turnover",
        "interval_volume",
        "mass_zero",
        "premarket_missing",
        "premarket_unexpected",
        "premarket_fields",
        "recovered_open",
        "price_review",
        "cross_table_close",
        "live_daily_volume",
        "feed_daily_totals",
        "us_conflict",
        "us_complementary",
        "us_duplicate",
    }
    report["counts"] = dict(counts)
    report["turnover_reasons"] = dict(
        Counter(reason for row in issues if row["kind"] == "turnover" for reason in row.get("reasons", []))
    )
    if scope in ("minutes", "live"):
        rows = sum(p["rows"] for p in report["partitions"].values())
        flagged = [row for row in issues if row["kind"] == "turnover"]
        report["turnover_summary"] = {
            "rows": rows,
            "flagged": len(flagged),
            "percent": round(len(flagged) * 100 / rows, 5) if rows else None,
            "symbols": len({row["ts_code"] for row in flagged}),
            "groups": len({(row["dataset"], row["ts_code"]) for row in flagged}),
            "directions": dict(Counter(row["direction"] for row in flagged)),
        }
    report["status"] = "incomplete" if counts.keys() - alerts else "review" if issues else "ok"
    report["checked_at"] = datetime.now(SHANGHAI).isoformat()
    return report


def _turnover_overlap(history, live):
    """Compare flags by instrument, market and minute in this run only."""
    if "incomplete" in (history["status"], live["status"]):
        return None
    feeds = {"stk_mins_1min": "rt_min", "etf_mins_1min": "rt_etf_min"}

    def warnings(report, names):
        return {
            (names[row["dataset"]], row["ts_code"], row["trade_time"]): tuple(
                row[k] for k in ("low", "high", "vol", "amount")
            )
            for row in report["issues"]
            if row["kind"] == "turnover" and row["dataset"] in names
        }

    a = warnings(history, feeds)
    b = warnings(live, {name: name for name in feeds.values()})
    common = a.keys() & b.keys()
    return {
        "both": len(common),
        "same_values": sum(a[key] == b[key] for key in common),
        "history_only": len(a.keys() - b.keys()),
        "live_only": len(b.keys() - a.keys()),
    }


def run(store, output, now, day=None, *, full=False):
    """Scheduled runs follow each market calendar. Explicit checks leave latest.json alone."""
    output = Path(output).resolve()
    if output.is_relative_to(store.root):
        raise ValueError("Store audit reports outside the quote archive")
    with lock_directory(output):
        run_id = datetime.now(SHANGHAI).strftime("%Y%m%dT%H%M%S%f")
        summary: dict = {"started": now.isoformat(), "sessions": [], "run": run_id}
        local = {}
        if day:
            china = [day]
        else:
            try:
                local = calendar(store)
                china = trading_days(local, now, 2) if local[now.strftime("%Y%m%d")] else []
            except ERRORS as exc:
                summary["calendar_error"] = str(exc)
                china = []
        plan = [("minutes", d) for d in china]
        if full:
            plan.extend((scope, d) for d in china for scope in ("premarket", "live"))
            try:
                if store.info("hk_tradecal", "static"):
                    hk = calendar(store, "hk_tradecal")
                    end = datetime.strptime(day, "%Y%m%d") if day else now
                    if hk[end.strftime("%Y%m%d")]:
                        plan.extend(("hk", d) for d in trading_days(hk, end, 1 if day else 2))
            except ERRORS as exc:
                summary["hk_calendar_error"] = str(exc)
            try:
                # The US close job refreshes seven sessions and can run on a Chinese holiday.
                us = calendar(store, "us_tradecal")
                end = datetime.strptime(day, "%Y%m%d") if day else now - timedelta(days=1)
                if us[end.strftime("%Y%m%d")]:
                    plan.extend(("us", d) for d in trading_days(us, end, 1 if day else 7))
            except ERRORS as exc:
                summary["us_calendar_error"] = str(exc)
        history = {}
        for scope, date in plan:
            watched = []
            if scope == "us":
                prior = read(output / "us" / f"{date}.json", {})
                watched = prior.get("issues", []) + prior.get("unverified", [])
            report = audit_day(store, date, scope, previous=watched, history=history.get(date))
            if full and scope == "minutes":
                history[date] = report
            if scope == "live":
                report["turnover_overlap"] = _turnover_overlap(history.pop(date), report)
            summary["sessions"].append(save_report(output, scope, report, run_id))
        states = {item["status"] for item in summary["sessions"]}
        if full and not day:
            if china and store.info("etf_basic"):
                try:
                    review = fund_roster_review(store, trading_days(local, now, 7))
                    summary["fund_roster"] = review
                    if review["symbol_days"]:
                        states.add("review")
                except ERRORS as exc:
                    summary["fund_roster_error"] = str(exc)
                    states.add("incomplete")
            try:
                if history_result := history_backfill(store, now):
                    summary["history_backfill"] = history_result
                    if history_result["issues"] or history_result.get("stock_samples"):
                        states.add("review")
            except ERRORS as exc:
                summary["history_backfill_error"] = str(exc)
                states.add("incomplete")
            try:
                if refreshes := us_refreshes(store, now):
                    summary["us_refreshes"] = refreshes
                    states.add("incomplete" if refreshes["failed"] else "review")
            except ERRORS as exc:
                summary["us_refresh_error"] = str(exc)
                states.add("incomplete")
        if any(key.endswith("calendar_error") for key in summary):
            states.add("incomplete")
        summary["status"] = next(
            (state for state in ("incomplete", "review", "ok") if state in states), "closed"
        )
        return finish_run(output, summary, run_id, not day)
