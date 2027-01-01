"""Bounded rechecks for whole partitions missing inside the minute archive."""

import asyncio
from datetime import timedelta

from finance_mcp.core.files import atomic, read

from ..quality.intraday import daily_units
from ..quality.minutes import grid, minute_gaps, minute_requirements
from ..store import source

# Earlier fund_daily records alone do not establish provider minute coverage.
START = {"1min": "20100101", "5min": "20090101", "15min": "20090101"}


def vacant(store, name, day):
    """Never promote a roster repair, an orphan file or an active retry to a fresh download."""
    return (
        not store.checked(".pending", day, source(name)).exists()
        and store.info(name, day) is None
        and not store.file(name, day).exists()
    )


def reserve(store, now, before, *, stock=False):
    """Reserve once across workers. Rotate failures behind all untried sessions."""
    today = now.strftime("%Y%m%d")
    cutoff = (now - timedelta(days=7)).strftime("%Y%m%d")
    roster, reference, prefix, limit = (
        ("stock_basic", "daily", "stk_mins", 1) if stock else ("etf_basic", "fund_daily", "etf_mins", 6)
    )
    path = store.state(roster, "static") / "minute-rechecks.json"
    with store.claim(roster, "minute-rechecks"):
        state = read(path, {})
        if state.get("day", "") >= today:
            return []
        previous = state.get("attempts", {})
        daily = set(store.days(reference, end=before))
        attempts = {}
        candidates = []
        for freq, start in START.items():
            name = f"{prefix}_{freq}"
            published = store.days(name)
            if not published:
                continue
            first = max(start, published[0][:4] + "0101")
            for day in daily.difference(published):
                if not first <= day <= published[-1] or day >= before:
                    continue
                key = f"{name}/{day}"
                last = previous.get(key, "")
                if last:
                    attempts[key] = last
                if last <= cutoff:
                    candidates.append((last, day, name))
        chosen = []
        for _, day, name in sorted(candidates):
            if vacant(store, name, day):
                attempts[f"{name}/{day}"] = today
                chosen.append((name, day))
                if len(chosen) == limit:
                    break
        atomic(path, {"day": today, "attempts": attempts})
        return chosen


async def admit(guard, endpoint, params):
    # The component also applies account quotas and invokes this on retries.
    await asyncio.sleep(1)
    if guard:
        await guard(endpoint, params)


def stock_sample(store, day, freq):
    """Prioritize dated aliases, then sample up to one native page. Never publish a sample."""
    details = {}
    refs = {}
    codes, _, strict = minute_requirements(store, "a_stock", day, freq, details, references=refs)
    daily = store.snapshot(["daily"], day, day)
    if daily.partitions["daily"][day] != refs["daily", day]:
        raise ValueError("Changed stock sample reference")
    units = daily_units(daily.table("daily", day), day, set(codes), strict)
    size = 6000 // len(grid(day, freq))
    sample = sorted(codes, key=lambda code: (code not in strict, code))[:size]
    if not sample:
        raise ValueError("Empty stock sample")
    return {code: units[code] for code in sample}, refs["daily", day]


async def probe_stock(client, store, target, day, guard):
    """Distinguish unavailable quotes, malformed bars and volume discrepancies."""
    freq = target.rsplit("_", 1)[1]
    volumes, revision = await asyncio.to_thread(stock_sample, store, day, freq)
    points = grid(day, freq)
    params = {"ts_code": ",".join(volumes), "freq": freq, "start_date": min(points), "end_date": max(points)}
    frame = await client.query("stk_mins", params, guard=guard)
    if (await asyncio.to_thread(store.info, "daily", day) or {}).get("revision") != revision:
        raise ValueError("Changed stock sample reference")
    absent = set(volumes)
    invalid = set()
    deltas = {}
    if not frame.empty:
        data = frame.assign(freq=freq)
        absent.difference_update(data.ts_code)
        invalid = set(minute_gaps(data, day, freq, volumes)) - absent
        totals = data.groupby("ts_code").vol.sum()
        deltas = {
            code: float(totals[code] - units)
            for code, units in volumes.items()
            if code not in invalid and code not in absent and totals[code] != units
        }
    return {
        "status": "sampled",
        "sampled": len(volumes),
        "daily_revision": revision,
        "absent": sorted(absent),
        "invalid": sorted(invalid),
        "volume_deltas": deltas,
    }
