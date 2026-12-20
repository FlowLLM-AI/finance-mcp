"""Live, in-memory feeds for embedded consumers with their own inbox storage."""

from datetime import datetime, timedelta

from . import binance, cls


async def news_read(
    *,
    source: str,
    start: datetime,
    end: datetime,
    cursor: dict | None = None,
    limit: int = 20,
) -> dict:
    """Read one page of changes. Persist next_cursor with the items, never ahead of them.

    start is the initial lower bound. Later pages resume from the cursor, even after downtime.
    """
    if source != "cls":
        raise ValueError(f"Unsupported live news source: {source}")
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected a positive page size")
    lower = since = start
    seen = {}
    if cursor is not None:
        try:
            since = datetime.fromisoformat(cursor["until"])
            lower = datetime.fromisoformat(cursor["from"])
            seen = cursor["seen"].copy()
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError("Invalid news cursor") from exc
        if not isinstance(seen, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in seen.items()
        ):
            raise ValueError("Invalid news cursor")
    if any(bound.utcoffset() is None for bound in (start, lower, since, end)):
        raise ValueError("Use timezone-aware datetimes")
    if lower > since or since - lower > timedelta(minutes=2):
        raise ValueError("Invalid news cursor window")
    if not cursor and end <= start:
        raise ValueError("Expected start before end")
    if end <= since:
        return {"items": [], "next_cursor": cursor}

    # Revisit recent stories for edits, but bound catch-up work after downtime.
    overlap = timedelta(minutes=2)
    end = min(end, since + timedelta(hours=1))
    rows = await cls.download(start=lower, end=end)
    changes = [row for row in rows if seen.get(row["news_id"], "") < row["modified_at"]]
    batch = changes[:limit]
    if len(changes) > limit:
        # Unread articles can share a second with the last item, or arrive late.
        end = max(since, datetime.fromisoformat(changes[limit]["published_at"]))
    boundary = max(lower, end - overlap)
    seen.update({row["news_id"]: row["modified_at"] for row in batch})
    keep = {
        row["news_id"]: seen[row["news_id"]]
        for row in rows
        if datetime.fromisoformat(row["published_at"]) >= boundary and row["news_id"] in seen
    }
    return {
        "items": batch,
        "next_cursor": {"from": boundary.isoformat(), "until": end.isoformat(), "seen": keep},
    }


async def market_realtime(*, dataset: str, symbol: str) -> dict:
    """Fetch a single live quote without publishing an unfinished historical bar."""
    if dataset != "binance_daily":
        raise ValueError(f"Unsupported live market dataset: {dataset}")
    return {"symbol": symbol, "closed": False, **await binance.current_day(symbol)}


__all__ = ["market_realtime", "news_read"]
