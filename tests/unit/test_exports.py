import subprocess
import sys
from importlib import import_module
from pkgutil import walk_packages

from flowllm import Application

import finance_mcp
from finance_mcp import FinanceMcpApp, components, steps
from finance_mcp.builtin import COLLECTION, DEFAULT
from finance_mcp.components import ConnectorComponent, Provider


def test_public_exports_resolve():
    for info in walk_packages(finance_mcp.__path__, "finance_mcp."):
        if info.ispkg:
            check_exports(import_module(info.name))
    check_exports(finance_mcp)


def check_exports(package):
    names = package.__all__
    assert names, package.__name__
    assert len(names) == len(set(names)), package.__name__
    for name in names:
        assert name in dir(package), (package.__name__, name)
        assert getattr(package, name) is not None


def test_application_uses_public_types_and_presets():
    app = FinanceMcpApp()
    assert app.spec.defaults == DEFAULT
    assert app.spec.presets["collection"] == COLLECTION
    assert app.modules == (components, steps)
    assert not app.registry.backends("task")
    assert app.registry.get("search", "dashscope") is components.DashscopeSearch
    assert app.registry.get("step", "collect_step") is steps.CollectStep
    _, managed, _ = FinanceMcpApp.plan({"presets": ["collection"]}, managed=True)
    assert "collect" not in app.config.jobs
    assert "collect" in managed.jobs
    assert not managed.jobs["manage_task"].enable_serve
    assert "manage_service" in managed.jobs
    for name in ("cls_news", "market_bars", "tushare_daily"):
        assert app.registry.get("connector", name) is ConnectorComponent
    for name in ("tushare", "binance"):
        assert app.registry.get("provider", name) is Provider
    builtins = Application().registry.backends("step")
    assert "collect_step" not in builtins
    registered = set(app.registry.backends("step").values())
    exported = {getattr(steps, name) for name in steps.__all__}
    assert registered == set(builtins.values()) | exported


def test_data_import_leaves_the_application_unloaded():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from finance_mcp.data import BaseDataConnector, EventHook, Ports, RunStore, StorageOp, Window

deferred = {"finance_mcp.app", "finance_mcp.components", "finance_mcp.steps", "finance_mcp.providers", "flowllm", "httpx"}
unexpected = deferred & sys.modules.keys()
assert not unexpected, unexpected
from finance_mcp import FinanceMcpApp
assert "finance_mcp.app" in sys.modules
""",
        ],
        check=True,
    )
