import subprocess
import sys
from importlib import import_module
from pkgutil import walk_packages

import finance_mcp
from finance_mcp import FinanceMcpApp, steps
from finance_mcp.builtin import COLLECTION, DEFAULT
from finance_mcp.components import ConnectorComponent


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
    assert not app.tasks.types
    assert app.registry.get("step", "collect_step") is steps.CollectStep
    _, managed, _ = FinanceMcpApp.plan({"presets": ["collection"]}, managed=True)
    assert not managed.jobs["manage_task"].enable_serve
    assert "manage_service" in managed.jobs
    assert app.registry.get("connector", "cls_news") is ConnectorComponent
    registered = set(app.registry.items["step"].values())
    assert {getattr(steps, name) for name in steps.__all__} <= registered


def test_data_import_leaves_the_application_unloaded():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from finance_mcp.data import BaseDataConnector, EventHook, Ports, RunStore, StorageOp, Window

unexpected = {"finance_mcp.app", "finance_mcp.providers", "flowllm", "httpx"} & sys.modules.keys()
assert not unexpected, unexpected
from finance_mcp import FinanceMcpApp
assert "finance_mcp.app" in sys.modules
""",
        ],
        check=True,
    )
