from flowllm import Application, AppSpec, run_cli

from ._version import __version__
from .builtin import COLLECTION, DEFAULT
from .registry import register


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        DEFAULT,
        register,
        presets={"collection": COLLECTION},
        skill_locales={"zh": "finance_mcp.builtin:skill/zh.yaml"},
    )


def main():
    run_cli(FinanceMcpApp)
