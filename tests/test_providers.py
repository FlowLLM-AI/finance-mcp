"""Exercise the in-memory API with no application or storage."""

import subprocess
import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from finance_mcp.plugins.finance.providers.market import binance, commodities
from finance_mcp.plugins.finance.providers.news import cls, rolling


def test_embedded_providers_load_without_application_or_storage(tmp_path):
    # The main test process has already imported the service during test collection.
    script = """
import sys
import finance_mcp
from finance_mcp import load_skill
assert set(finance_mcp.__all__) <= set(dir(finance_mcp))
assert load_skill()
assert {'reme_app', 'finance_mcp.core.files', 'httpx'}.isdisjoint(sys.modules)
from finance_mcp.plugins.finance.providers.market import binance, commodities
from finance_mcp.plugins.finance.providers.news import cls, rolling
from finance_mcp.plugins.finance.providers.tushare import response


def assert_runtime_unloaded():
    assert 'reme_app' not in sys.modules
    for name in sys.modules:
        if name.startswith('finance_mcp.'):
            assert not {'steps', 'components', 'schema'}.intersection(name.split('.')), name


assert_runtime_unloaded()
assert not any(name.startswith('finance_mcp.plugins.') and name.endswith('.store') for name in sys.modules)
from finance_mcp import Market, Snapshot
from finance_mcp.plugins.finance.data import tushare
assert Market is tushare.Market and Snapshot is tushare.Snapshot
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid
from finance_mcp.plugins.finance.data.tushare.audit.runner import audit_day
from finance_mcp.plugins.finance.data.tushare.query.reader import PartitionView
from finance_mcp.plugins.finance.data.market import Series
assert len(grid("20240103", "1min")) == 241
assert_runtime_unloaded()
"""
    subprocess.run([sys.executable, "-I", "-c", script], cwd=tmp_path, check=True)
    assert not (tmp_path / ".finance-mcp").exists()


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
        page = await cls.read_changes(start=start, end=end, limit=1, cursor=cursor)
        assert page["items"] == [row]
        assert download.call_args.kwargs["start"] == start
        cursor = page["next_cursor"]
    assert cursor is not None
    assert cursor["until"] == end.isoformat()
    repeat = await cls.read_changes(start=start, end=end, cursor=cursor)
    assert repeat == {"items": [], "next_cursor": cursor}
    assert download.await_count == 3


async def test_invalid_live_queries_do_not_request_a_provider(monkeypatch):
    fetch = AsyncMock()
    monkeypatch.setattr(cls, "request", fetch)
    monkeypatch.setattr(binance, "request", fetch)
    monkeypatch.setattr(commodities, "request", fetch)
    monkeypatch.setattr("finance_mcp.core.http.request", fetch)
    start = datetime(2026, 12, 19, tzinfo=UTC)
    end = start + timedelta(minutes=5)
    with pytest.raises(ValueError, match="Unsupported"):
        await rolling.download("unknown")
    with pytest.raises(ValueError, match="positive"):
        await cls.read_changes(start=start, end=end, limit=0)
    with pytest.raises(ValueError, match="before"):
        await cls.read_changes(start=end, end=end)
    with pytest.raises(ValueError, match="timezone"):
        await cls.read_changes(start=start, end=end.replace(tzinfo=None))
    for cursor in ({}, {"from": end.isoformat(), "until": start.isoformat(), "seen": {}}):
        with pytest.raises(ValueError, match="cursor"):
            await cls.read_changes(start=start, end=end, cursor=cursor)
    with pytest.raises(ValueError, match="Unsupported"):
        await rolling.download("cls")
    with pytest.raises(ValueError, match="symbol"):
        await binance.current_day("../BTC")
    with pytest.raises(ValueError, match="symbol"):
        await binance.history("../BTC", start, end, daily=False)
    with pytest.raises(ValueError, match="symbol"):
        await commodities.spot("unknown")
    with pytest.raises(ValueError, match="symbol"):
        await commodities.daily("unknown", start.date(), fetch)
    with pytest.raises(ValueError, match="timezone"):
        await binance.history("BTCUSDT", start.replace(tzinfo=None), end, daily=False)
    with pytest.raises(ValueError, match="whole minutes"):
        await binance.history("BTCUSDT", start, end + timedelta(seconds=1), daily=False)
    with pytest.raises(ValueError, match="Shanghai"):
        await binance.history("BTCUSDT", start, start + timedelta(days=1), daily=True)
    future = datetime.now(UTC).replace(second=0, microsecond=0) + timedelta(days=1)
    with pytest.raises(ValueError, match="closed"):
        await binance.history("BTCUSDT", future - timedelta(minutes=1), future, daily=False)
    fetch.assert_not_awaited()
