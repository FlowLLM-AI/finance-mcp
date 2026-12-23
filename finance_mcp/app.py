from flowllm import Application, AppSpec, run_cli

from . import components
from ._version import __version__
from .steps import market, news, tushare


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        "finance_mcp:builtin/config/default.yaml",
        presets={"tushare": "finance_mcp:builtin/config/tushare.yaml"},
    )
    modules = (components, market, news, tushare)


def main():
    run_cli(FinanceMcpApp)
