"""Resolve stock directory rows for a single trading date without changing the archive."""

from collections import defaultdict
from datetime import date

IDENTITY = ("symbol", "exchange", "market", "name", "fullname", "curr_type")


def _listing_pair(rows):
    if len(rows) != 2 or {r.get("list_status") for r in rows} != {"L", "UN"}:
        return None
    first, second = rows
    if any(first.get(field) != second.get(field) for field in IDENTITY):
        return None
    if any(r.get("delist_date") for r in rows):
        return None
    start = first.get("list_date")
    if (
        not isinstance(start, str)
        or start != second.get("list_date")
        or len(start) != 8
        or not start.isdigit()
    ):
        return None
    try:
        date.fromisoformat(start)
    except ValueError:
        return None
    return first if first["list_status"] == "L" else second


def stock_listings(rows, day):
    """T39: listing status pages can overlap on IPO day. Isolate all other duplicate keys."""
    grouped = defaultdict(list)
    for row in rows:
        if not row.get("ts_code"):
            raise ValueError("Missing stock directory symbol")
        grouped[row["ts_code"]].append(row)

    selected, resolved, conflicts = [], [], []
    for code, records in grouped.items():
        if len(records) == 1:
            selected.append(records[0])
        elif listed := _listing_pair(records):
            if listed["list_date"] <= day:
                selected.append(listed)
                resolved.append(code)
        else:
            conflicts.append(code)
    return selected, {"listed_over_unlisted": sorted(resolved), "listing_conflicts": sorted(conflicts)}
