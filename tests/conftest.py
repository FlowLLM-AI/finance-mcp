"""Isolate each application and share its configured Tushare client."""

import pytest

from finance_mcp import FinanceMcpApp


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as service:
        yield service


@pytest.fixture
async def client(app):
    return await app.graph.get("tushare", "default")
