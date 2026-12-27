"""Finance MCP application entry point."""

from reme.app import Application

from .._version import __version__


class FinanceMcpApp(Application):
    app_name = "finance-mcp"
    version = __version__
    launch_env = ("TUSHARE_TOKEN", "TUSHARE_RPM", "GOLD_API_KEY", "FINANCE_METALS_ENABLED")
    defaults = "finance_mcp:builtin/config/default.yaml"
