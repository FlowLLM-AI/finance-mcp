"""Isolate each application and share its configured Tushare client."""

import pytest

from finance_mcp import FinanceMcpApp


@pytest.fixture
def disabled_schedules():
    """Keep all default jobs, but never contact a provider during a service test."""
    defaults = FinanceMcpApp.plan({}, managed=True).config
    return {name: {"enabled": False} for name in defaults.schedules}


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as service:
        yield service


@pytest.fixture
async def client(app):
    return await app.component("tushare")
