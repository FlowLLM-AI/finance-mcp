"""Exercise the in-memory API with no application or storage."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from finance_mcp.feeds import binance, cls, market_realtime, news_read


async def test_page_boundary_keeps_the_initial_lower_bound_and_same_second_ids(monkeypatch):
    start = datetime(2026, 12, 19, tzinfo=UTC)
    end = start + timedelta(minutes=5)
    rows = [
        {"news_id": str(i), "published_at": start.isoformat(), "modified_at": start.isoformat()}
        for i in range(3)
    ]
    download = AsyncMock(return_value=rows)
    monkeypatch.setattr(cls, "download", download)
    cursor = None
    for row in rows:
        page = await news_read(source="cls", start=start, end=end, limit=1, cursor=cursor)
        assert page["items"] == [row]
        assert download.call_args.kwargs["start"] == start
        cursor = page["next_cursor"]
    assert cursor is not None
    assert cursor["until"] == end.isoformat()
    repeat = await news_read(source="cls", start=start, end=end, cursor=cursor)
    assert repeat == {"items": [], "next_cursor": cursor}
    assert download.await_count == 3


async def test_invalid_live_queries_do_not_request_a_provider(monkeypatch):
    fetch = AsyncMock()
    monkeypatch.setattr(cls, "request", fetch)
    monkeypatch.setattr(binance, "request", fetch)
    start = datetime(2026, 12, 19, tzinfo=UTC)
    end = start + timedelta(minutes=5)
    with pytest.raises(ValueError, match="Unsupported"):
        await news_read(source="unknown", start=start, end=end)
    with pytest.raises(ValueError, match="positive"):
        await news_read(source="cls", start=start, end=end, limit=0)
    with pytest.raises(ValueError, match="before"):
        await news_read(source="cls", start=end, end=end)
    with pytest.raises(ValueError, match="timezone"):
        await news_read(source="cls", start=start, end=end.replace(tzinfo=None))
    for cursor in ({}, {"from": end.isoformat(), "until": start.isoformat(), "seen": {}}):
        with pytest.raises(ValueError, match="cursor"):
            await news_read(source="cls", start=start, end=end, cursor=cursor)
    with pytest.raises(ValueError, match="Unsupported"):
        await market_realtime(dataset="unknown", symbol="BTCUSDT")
    with pytest.raises(ValueError, match="symbol"):
        await market_realtime(dataset="binance_daily", symbol="../BTC")
    fetch.assert_not_awaited()
