from flowllm import Application, AppSpec, run_cli

from . import components, steps
from ._version import __version__


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        "finance_mcp:builtin/config/default.yaml",
        presets={"tushare": "finance_mcp:builtin/config/tushare.yaml"},
        skill_locales={
            "en": "finance_mcp:builtin/skills/finance-mcp/en.yaml",
            "zh": "finance_mcp:builtin/skills/finance-mcp/zh.yaml",
        },
    )
    modules = (components, steps)


def main():
    run_cli(FinanceMcpApp)
