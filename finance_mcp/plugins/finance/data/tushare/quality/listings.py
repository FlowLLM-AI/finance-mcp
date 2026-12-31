"""Resolve stock and ETF listings for one trading day without changing source records."""

from collections import defaultdict
from datetime import date

from ..store import digest

STOCK_IDENTITY = ("symbol", "exchange", "market", "name", "fullname", "curr_type")
ETF_IDENTITY = ("exchange", "cname", "csname", "index_code", "mgr_name", "etf_type")


def _valid_date(value):
    if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _listing_pair(rows, etf):
    pending = "P" if etf else "UN"
    if len(rows) != 2 or {r.get("list_status") for r in rows} != {"L", pending}:
        return None
    listed, other = rows if rows[0]["list_status"] == "L" else rows[::-1]
    fields = ETF_IDENTITY if etf else STOCK_IDENTITY
    if any(listed.get(field) != other.get(field) for field in fields):
        return None
    if any(r.get("delist_date") for r in rows):
        return None
    start = listed.get("list_date")
    if not _valid_date(start):
        return None
    if etf:
        # T40: the pending ETF page often has no setup date or listing date.
        if not (listed.get("cname") or listed.get("csname")):
            return None
        if listed.get("exchange") != listed["ts_code"].rsplit(".", 1)[-1]:
            return None
        if other.get("setup_date") and other["setup_date"] != listed.get("setup_date"):
            return None
        if not other.get("list_date"):
            return listed
    return listed if other.get("list_date") == start else None


def resolve_listings(rows, day, *, etf=False):
    """T39/T40: resolve a single status transition and isolate other duplicate keys."""
    grouped = defaultdict(list)
    for row in rows:
        if not row.get("ts_code"):
            raise ValueError("Missing directory symbol")
        grouped[row["ts_code"]].append(row)

    selected, resolved, conflicts = [], [], []
    for code, records in grouped.items():
        if len(records) == 1:
            row = records[0]
            if row.get("list_status") == "L" and row.get("list_date") and not _valid_date(row["list_date"]):
                conflicts.append(code)
            else:
                selected.append(row)
        elif listed := _listing_pair(records, etf):
            if listed["list_date"] <= day:
                selected.append(listed)
                resolved.append(code)
        else:
            conflicts.append(code)
    return selected, {"listed_over_unlisted": sorted(resolved), "listing_conflicts": sorted(conflicts)}


def historical_etf_symbols(store):
    """Use only the set of codes. Dated fund quotes determine historical membership."""
    snapshot = store.snapshot(["etf_basic"], allow_conflicts=True)
    info = store.info("etf_basic")
    revision = snapshot.partitions["etf_basic"]["static"]
    if (
        not info
        or info.get("status") not in (None, "conflicted")
        or info.get("revision") != revision
        or digest(store.file("etf_basic")) != revision
    ):
        raise ValueError("Invalid or changed ETF directory")
    symbols = snapshot.table("etf_basic", columns=["ts_code"])["ts_code"]
    codes = set(symbols)
    if (
        len(symbols) != info["rows"]
        or not codes
        or not all(isinstance(code, str) and code.strip() for code in codes)
    ):
        raise ValueError("Invalid ETF directory symbols")
    return codes, snapshot
