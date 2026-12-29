"""Verify market partitions and reconcile UTC minutes against UTC+8 daily candles."""

from datetime import UTC, datetime, time

from finance_mcp.core.dates import DAY, MINUTE, SHANGHAI

from .store import Series


def compact(values, step):
    """Turn ordered missing dates/minutes into half-open intervals."""
    groups = []
    for point in values:
        if not groups or groups[-1][1] != point:
            groups.append([point, point + step])
        else:
            groups[-1][1] += step
    return groups


def coverage(series: Series, start, end):
    days = []
    for day, rows, _, meta, valid in series.scan(start, end, verify=True):
        keys = [row[series.key] for row in rows]
        unique = set(keys)
        missing = []
        expected = None
        if series.minute:
            left = datetime.combine(day, datetime.min.time(), UTC)
            first, stop = max(start, left), min(end, left + DAY)
            expected = (stop - first) // MINUTE
            missing = compact(
                (first + i * MINUTE for i in range(expected) if first + i * MINUTE not in unique), MINUTE
            )
        elif series.dataset == "binance_daily":
            expected = 1
            if not rows:
                missing = [[day, day + DAY]]
        status = "available" if rows else "unknown"
        if expected is not None:
            status = "complete" if not missing and len(unique) == expected == len(rows) else "missing"
        if not valid and (meta or rows):
            status = "damaged"
        days.append(
            {
                "day": day.isoformat(),
                "status": status,
                "expected": expected,
                "rows": len(rows),
                "duplicates": len(rows) - len(unique),
                "verified": bool(valid and meta),
                "last": max(unique).isoformat() if unique else None,
                "missing": [[a.isoformat(), b.isoformat()] for a, b in missing],
            }
        )
    return {
        "days": days,
        "complete": bool(days) and all(d["status"] == "complete" for d in days)
        if series.dataset.startswith("binance_")
        else None,
    }


def reconcile(series, day):
    """Check the seven shared fields across two UTC minute partitions."""
    start = datetime.combine(day, time.min, SHANGHAI)
    end = start + DAY
    daily = Series(series.root, "binance_daily", series.symbol)
    bars = [r for _, rows, *_ in series.scan(start.astimezone(UTC), end.astimezone(UTC)) for r in rows]
    candles = [r for _, rows, *_ in daily.scan(start, end) for r in rows]
    if (
        not candles
        or len(bars) != 1440
        or any(r["open_time"] != start + i * MINUTE for i, r in enumerate(bars))
    ):
        return "unavailable"
    calculated = {
        "open": bars[0]["open"],
        "close": bars[-1]["close"],
        "high": max(r["high"] for r in bars),
        "low": min(r["low"] for r in bars),
        **{k: sum(r[k] for r in bars) for k in ("volume", "quote_volume", "trade_count")},
    }
    return "match" if all(candles[0][k] == v for k, v in calculated.items()) else "mismatch"


def check_minutes(series, check_day):
    start = datetime.combine(check_day, time.min, UTC)
    for day in coverage(series, start, start + DAY)["days"]:
        if day["status"] == "damaged":
            series.mark(start, start + DAY, True)
            continue
        for a, b in day["missing"]:
            series.mark(datetime.fromisoformat(a), datetime.fromisoformat(b), True)
