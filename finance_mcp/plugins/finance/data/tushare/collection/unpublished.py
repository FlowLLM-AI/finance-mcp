"""Bounded rechecks for whole ETF partitions missing inside the minute archive."""

import asyncio
from datetime import timedelta

from finance_mcp.core.files import atomic, read

from ..store import source

# Earlier fund_daily records alone do not establish provider minute coverage.
START = {"etf_mins_1min": "20100101", "etf_mins_5min": "20090101", "etf_mins_15min": "20090101"}


def vacant(store, name, day):
    """Never promote a roster repair, an orphan file or an active retry to a fresh download."""
    return (
        not store.checked(".pending", day, source(name)).exists()
        and store.info(name, day) is None
        and not store.file(name, day).exists()
    )


def reserve(store, now, before):
    """Reserve once across workers. Rotate failures behind all untried sessions."""
    today = now.strftime("%Y%m%d")
    cutoff = (now - timedelta(days=7)).strftime("%Y%m%d")
    path = store.state("etf_basic", "static") / "minute-rechecks.json"
    with store.claim("etf_basic", "minute-rechecks"):
        state = read(path, {})
        if state.get("day", "") >= today:
            return []
        previous = state.get("attempts", {})
        daily = set(store.days("fund_daily", end=before))
        attempts = {}
        candidates = []
        for name, start in START.items():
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
                if len(chosen) == 6:
                    break
        atomic(path, {"day": today, "attempts": attempts})
        return chosen


async def admit(guard, endpoint, params):
    # The component also applies account quotas and invokes this on retries.
    await asyncio.sleep(1)
    if guard:
        await guard(endpoint, params)
