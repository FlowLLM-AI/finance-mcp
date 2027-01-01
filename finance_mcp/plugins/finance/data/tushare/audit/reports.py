"""Versioned local audit results. A missing input must never count as a recovery."""

import json
from collections import Counter

from finance_mcp.core.files import atomic, read

from ..quality.listings import historical_etf_symbols
from ..quality.roster import fund_gaps

IDENTITY = ("kind", "dataset", "market", "ts_code", "exchange", "trade_time", "minutes")


def issue_key(row):
    # Ignore mutable measurements (e.g. amount) when comparing the same observation.
    return json.dumps([row.get(k) for k in IDENTITY], separators=(",", ":"))


def save_report(output, scope, report, run_id):
    date = report["day"]
    relative = f"{date}.json" if scope == "minutes" else f"{scope}/{date}.json"
    path = output / relative
    previous = read(path, {})
    if previous and (previous.get("day") != date or previous.get("scope", "minutes") != scope):
        raise ValueError("Audit scope or session mismatch")
    old = {issue_key(r): r for k in ("issues", "unverified") for r in previous.get(k, [])}
    current = {issue_key(r): r for r in report["issues"]}
    unseen = [old[k] for k in sorted(old.keys() - current.keys())]
    for row in report["issues"]:
        prior = old.get(issue_key(row))
        row["change"] = "ongoing" if prior else "new"
        if prior and "fields" in row:
            key = "conflicting_fields" if row["kind"] == "us_conflict" else "fields"
            before, now = set(prior.get(key, [])), set(row[key])
            if before != now:
                row["added_fields"] = sorted(now - before)
                row["removed_fields"] = sorted(before - now)
    incomplete = report["status"] == "incomplete"
    for row in unseen:
        row["change"] = "unverified" if incomplete else "resolved"
    report["scope"] = scope
    report["unverified"] = unseen if incomplete else []
    report["resolved"] = [] if incomplete else unseen
    report["changes"] = {
        "new": len(current.keys() - old.keys()),
        "ongoing": len(current.keys() & old.keys()),
        "resolved": len(report["resolved"]),
        "unverified": len(report["unverified"]),
    }
    report["previous_check"] = previous.get("checked_at")
    archive = f"runs/{run_id}/{relative}"
    atomic(output / archive, report)
    atomic(path, report)
    return {
        "report": archive,
        **{
            k: report[k]
            for k in (
                "turnover_summary",
                "turnover_overlap",
                "feed_comparison",
                "price_quality",
                "live_coverage",
            )
            if k in report
        },
        **{
            k: report[k]
            for k in ("scope", "day", "status", "counts", "turnover_reasons", "checked_at", "changes")
        },
    }


def finish_run(output, summary, run_id, scheduled):
    """Keep old days visible even after they leave the rolling audit window."""
    outstanding = read(output / "outstanding.json", {})
    totals = Counter()
    for item in summary["sessions"]:
        key = f"{item['scope']}/{item['day']}"
        totals.update(item["changes"])
        if item["counts"] or item["changes"]["unverified"] or item["status"] == "incomplete":
            outstanding[key] = item
        else:
            outstanding.pop(key, None)
    summary["changes"] = dict(totals)
    summary["outstanding_sessions"] = len(outstanding)
    atomic(output / "outstanding.json", outstanding)
    atomic(output / "runs" / run_id / "summary.json", summary)
    if scheduled:
        atomic(output / "latest.json", summary)
    return summary


def save_fund_gaps(store, output):
    """Inventory all archived fund sessions without touching the download queue."""
    output = output.resolve()
    if output.is_relative_to(store.root):
        raise ValueError("Store audit reports outside the quote archive")
    codes, roster = historical_etf_symbols(store)
    revision = roster.partitions["etf_basic"]["static"]
    gaps = list(fund_gaps(store, codes))
    if (store.info("etf_basic") or {}).get("revision") != revision:
        raise ValueError("Changed fund roster during scan")
    missing = Counter()
    for gap in gaps:
        missing.update({k: len(v) for k, v in gap.get("missing", {}).items()})
    summary = {
        "status": "incomplete" if gaps else "ok",
        "etf_basic": revision,
        "affected_sessions": len(gaps),
        "unverified": sum("error" in gap for gap in gaps),
        "missing_by_frequency": dict(missing),
        "unpublished": sum(len(gap.get("unpublished", [])) for gap in gaps),
        "outside_live_roster": sum(len(gap.get("outside_live_roster", [])) for gap in gaps),
    }
    atomic(output / "fund-gaps.json", dict(summary, gaps=gaps))
    return summary
