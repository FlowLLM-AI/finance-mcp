from flowllm import Application, AppSpec, run_cli

from . import steps
from ._version import __version__
from .components import connector
from .steps import tushare


class FinanceMcpApp(Application):
    spec = AppSpec("finance-mcp", __version__, "finance_mcp:builtin/config/default.yaml")
    modules = (connector, steps, tushare)


def main():
    run_cli(FinanceMcpApp)
