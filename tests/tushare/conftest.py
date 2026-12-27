"""Share the isolated application and verify worker-thread execution."""

import threading
from functools import wraps

import pytest

from finance_mcp import FinanceMcpApp


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("FINANCE_MCP_TOKEN", raising=False)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    monkeypatch.setenv("TUSHARE_RPM", "60000")
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as instance:
        yield instance


@pytest.fixture
def check_workers(monkeypatch):
    """Check actual thread affinity without relying on wall-clock thresholds."""
    loop_thread = threading.get_ident()
    pending = set()
    blocked = set()

    def watch(owner, name):
        original = getattr(owner, name)
        pending.add(name)

        @wraps(original)
        def checked(*args, **kwargs):
            pending.discard(name)
            if threading.get_ident() == loop_thread:
                blocked.add(name)
            return original(*args, **kwargs)

        monkeypatch.setattr(owner, name, checked)

    def register(*methods):
        for owner, name in methods:
            watch(owner, name)

    yield register
    assert not blocked, f"Blocking work on the event loop: {blocked}"
    assert not pending, f"Untested operations: {pending}"
