from flowllm import Application, AppSpec, run_cli

from ._version import __version__
from .components.market import backends as market_components
from .components.news import backends as news_components
from .components.tushare import pro as tushare_components
from .steps import market, news, tushare


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        "finance_mcp:builtin/config/default.yaml",
        presets={"tushare": "finance_mcp:builtin/config/tushare.yaml"},
    )
    modules = (news_components, market_components, tushare_components, market, news, tushare)


def main():
    run_cli(FinanceMcpApp)
