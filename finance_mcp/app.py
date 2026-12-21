from flowllm import Application, AppSpec, run_cli

from . import components, steps
from ._version import __version__


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        "finance_mcp:builtin/config/default.yaml",
        presets={"tushare": "finance_mcp:builtin/config/tushare.yaml"},
    )
    modules = (components, steps)


def main():
    run_cli(FinanceMcpApp)
