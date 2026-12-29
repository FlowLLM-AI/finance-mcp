"""Share request quotas and defer history work during protected intervals."""

import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.components.tushare import pro as tushare
from finance_mcp.plugins.finance.data.tushare.collection import schedule
from finance_mcp.plugins.finance.providers.tushare import response

from .samples import CODE, DAY, page


async def test_default_quota_and_snapshot_spacing(client, monkeypatch):
    monkeypatch.setattr(tushare, "time", SimpleNamespace(time=lambda: 100.0))
    assert client._claim("account", "rt_k", 0.2) == 0
    assert client._claim("account", "daily", 0.2) == pytest.approx(0.2)
    assert client._claim("account", "rt_k", 0.2) == 3
    assert client._claim("other", "rt_etf_k", 0.2) == 0
    assert client._claim("other", "rt_etf_k", 0.2) == 1.5


@pytest.mark.parametrize(
    ("clock", "name", "opened", "pause"),
    [
        ("09:19", "us_daily", 1, False),
        ("09:20", "us_daily", 1, True),
        ("09:25", "stk_limit", 1, False),
        ("09:25", "suspend_d", 1, False),
        ("10:00", "suspend_d", 1, True),
        ("09:26", "stk_auction", 1, False),
        ("09:30", "stk_auction", 1, True),
        ("12:00", "index_global", 1, True),
        ("12:00", "index_global", 0, False),
        ("15:05", "us_daily", 1, True),
        ("15:10", "us_daily", 1, False),
    ],
)
async def test_scheduled_download_protection(client, monkeypatch, clock, name, opened, pause):
    now = datetime.fromisoformat(f"2024-01-03T{clock}").replace(tzinfo=SHANGHAI)
    monkeypatch.setattr(schedule, "datetime", SimpleNamespace(now=lambda tz: now))
    client.store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [opened]}))
    sleep = AsyncMock()
    monkeypatch.setattr(schedule, "asyncio", SimpleNamespace(sleep=sleep, to_thread=asyncio.to_thread))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    await schedule.guard(client.store, name, {"trade_date": DAY})
    waits = [c.args[0] for c in sleep.await_args_list if c.args[0] > 0]
    assert waits == ([(now.replace(hour=15, minute=10) - now).total_seconds()] if pause else [])


async def test_real_http_retry_gate(client, monkeypatch, check_workers):
    import httpx

    check_workers(
        (httpx.AsyncClient, "__init__"),
        (httpx.Response, "json"),
        (response, "_dataframe"),
        (Market, "observe"),
    )
    responses = iter([httpx.Response(429), httpx.Response(200, json=page(["ts_code"], [CODE]))])

    async def send(*args, **kwargs):
        return next(responses)

    monkeypatch.setattr(httpx.AsyncClient, "request", send)
    gate = AsyncMock()
    await client.query("daily", {}, guard=gate)
    assert gate.await_count == 2
