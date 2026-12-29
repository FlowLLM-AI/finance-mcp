"""Recheck fund membership against dated evidence, independently of the live collector."""

from polars.exceptions import PolarsError

from finance_mcp.core.files import read

from .aliases import historical_codes


def _session(store, roster, added, day):
    import polars as pl

    daily = store.snapshot(["fund_daily"], day, day)
    frame = daily.table("fund_daily", day)
    if frame["ts_code"].null_count():
        raise ValueError(f"Missing daily fund symbol on {day}")
    listed = {c for c in frame["ts_code"] if c.endswith((".SH", ".SZ"))}
    # A conversion may reset list_date. Use the same dated symbols as the
    # minute download, including a predecessor known only in the daily file.
    expected = historical_codes(frame, day, listed & roster, fund=True, fund_symbols=roster)
    if not expected or (added is not None and added.isdisjoint(expected | listed)):
        return None

    revisions = {"fund_daily": daily.partitions["fund_daily"][day]}
    missing, absent = {}, []
    for freq in ("1min", "5min", "15min"):
        name = f"etf_mins_{freq}"
        info = store.info(name, day)
        if not info:
            absent.append(name)
            continue
        revisions[name] = info["revision"]
        with store.pinned_path(name, day, info["revision"]) as path:
            column = pl.read_parquet(path, columns=["ts_code"])["ts_code"]
        if info.get("status") or len(column) != info["rows"] or column.null_count():
            raise ValueError(f"Invalid {name}/{day}")
        if lost := expected - set(column.unique()):
            missing[name] = sorted(lost)
    # The original universe is an observation, never a target for backfill.
    fixed = read(store.state("rt_etf_min", day) / "universe.json")
    outside = []
    if fixed is not None:
        traded = set(frame.filter(pl.col("vol") > 0)["ts_code"])
        outside = sorted((expected & traded) - set(fixed))
    for name, revision in revisions.items():
        if (store.info(name, day) or {}).get("revision") != revision:
            raise ValueError(f"Changed {name}/{day} during roster scan")
    if missing or absent or outside:
        return {"day": day, "missing": missing, "unpublished": absent, "outside_live_roster": outside}
    return None


def fund_gaps(store, roster, *, added=None, end="99999999"):
    """Continue past a broken session without declaring the scan complete."""
    days = store.days("fund_daily", end=end)
    if not days or not roster:
        raise ValueError("No fund sessions or empty roster")
    for day in reversed(days):
        try:
            if gap := _session(store, roster, added, day):
                yield gap
        except (OSError, ValueError, KeyError, TypeError, PolarsError) as exc:
            yield {"day": day, "error": str(exc)}
