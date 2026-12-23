"""Inspect local minute, premarket and US partitions without starting the service or calling Tushare."""

import argparse
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from polars.exceptions import PolarsError

from ...components.tushare.audit_log import finish_run, save_report
from ...components.tushare.intraday import compare_intervals, daily_units, inspect_bars, intervals
from ...components.tushare.store import SHANGHAI, Market, digest, source
from ...utils.files import lock_directory, read
from .checks import US_TABLES, live_minutes, premarket, us_quotes
from .minutes import grid, minute_gaps, minute_requirements, valid_prices
from .schedule import calendar, trading_days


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


def _partition(store, day, name, step, codes, volumes, strict, report):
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
    inspect_bars(frame, name, volumes, strict, issues)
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
    if fund:
        revisions["etf_basic"] = _version(store, "etf_basic", "static")["revision"]
    details = {}
    roster, _, strict15 = minute_requirements(store, market, day, "15min", details)
    if not roster:
        raise ValueError("Empty reference roster")
    codes = set(roster)
    frame = store.snapshot([daily], day, day).table(daily, day, columns=["ts_code", "trade_date", "vol"])
    exact = details.get("expected_volume", {})
    volumes = daily_units(frame, day, codes, exact)
    report["rosters"][prefix] = details
    by_step = {}
    for step in (1, 5, 15):
        name = f"{prefix}_mins_{step}min"
        if store.checked(".pending", day, source(name)).exists():
            report["issues"].append({"kind": "pending", "dataset": name})
        try:
            table = _partition(
                store, day, name, step, codes, volumes, strict15 if step == 15 else exact, report
            )
            if table is not None:
                by_step[step] = table
        except (OSError, ValueError, KeyError, TypeError, PolarsError) as exc:
            report["issues"].append({"kind": "unavailable", "dataset": name, "error": str(exc)})
    compare_intervals(by_step, prefix, report["issues"])


ERRORS = (OSError, ValueError, KeyError, TypeError, PolarsError)


def audit_day(store, day, scope="minutes", *, previous=()):
    if len(day) != 8 or not day.isascii() or not day.isdigit():
        raise ValueError("Expected YYYYMMDD")
    datetime.strptime(day, "%Y%m%d")
    report: dict = {"day": day, "revisions": {}, "partitions": {}, "rosters": {}, "issues": []}
    issues = report["issues"]
    if scope == "minutes":
        jobs = [(k, _market, (store, k, day, report)) for k in ("stk", "etf")]
    elif scope == "live":
        jobs = [(k, live_minutes, (store, day, k, report)) for k in ("rt_min", "rt_etf_min")]
    elif scope == "premarket":
        jobs = [("stk_premarket", premarket, (store, day, report))]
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
    counts = Counter(row["kind"] for row in issues)
    alerts = {
        "daily_volume",
        "turnover",
        "interval_volume",
        "mass_zero",
        "premarket_missing",
        "premarket_unexpected",
        "premarket_fields",
        "live_daily_volume",
        "us_conflict",
        "us_complementary",
        "us_duplicate",
    }
    report["counts"] = dict(counts)
    report["turnover_reasons"] = dict(
        Counter(reason for row in issues if row["kind"] == "turnover" for reason in row.get("reasons", []))
    )
    report["status"] = "incomplete" if counts.keys() - alerts else "review" if issues else "ok"
    report["checked_at"] = datetime.now(SHANGHAI).isoformat()
    return report


def run(store, output, now, day=None, *, full=False):
    """Scheduled runs follow each market calendar. Explicit checks leave latest.json alone."""
    output = Path(output).resolve()
    if output.is_relative_to(store.root):
        raise ValueError("Store audit reports outside the quote archive")
    with lock_directory(output):
        run_id = datetime.now(SHANGHAI).strftime("%Y%m%dT%H%M%S%f")
        summary: dict = {"started": now.isoformat(), "sessions": [], "run": run_id}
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
                # The US close job refreshes seven sessions and can run on a Chinese holiday.
                us = calendar(store, "us_tradecal")
                end = datetime.strptime(day, "%Y%m%d") if day else now - timedelta(days=1)
                if us[end.strftime("%Y%m%d")]:
                    plan.extend(("us", d) for d in trading_days(us, end, 1 if day else 7))
            except ERRORS as exc:
                summary["us_calendar_error"] = str(exc)
        for scope, date in plan:
            watched = []
            if scope == "us":
                prior = read(output / "us" / f"{date}.json", {})
                watched = prior.get("issues", []) + prior.get("unverified", [])
            report = audit_day(store, date, scope, previous=watched)
            summary["sessions"].append(save_report(output, scope, report, run_id))
        states = {item["status"] for item in summary["sessions"]}
        if "calendar_error" in summary or "us_calendar_error" in summary:
            states.add("incomplete")
        summary["status"] = next(
            (state for state in ("incomplete", "review", "ok") if state in states), "closed"
        )
        return finish_run(output, summary, run_id, not day)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--day", help="Audit one YYYYMMDD instead of the scheduled two sessions")
    parser.add_argument(
        "--full", action="store_true", help="Also inspect premarket, live minutes and US daily conflicts"
    )
    args = parser.parse_args()
    result = run(Market(args.root), args.output, datetime.now(SHANGHAI), args.day, full=args.full)
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "incomplete" else 0


if __name__ == "__main__":
    raise SystemExit(main())
