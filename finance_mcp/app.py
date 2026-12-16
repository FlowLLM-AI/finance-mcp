from flowllm import Application, AppSpec, run_cli

from . import components, steps
from ._version import __version__
from .builtin import COLLECTION, DEFAULT


class FinanceMcpApp(Application):
    spec = AppSpec(
        "finance-mcp",
        __version__,
        DEFAULT,
        presets={"collection": COLLECTION},
        skill_locales={"zh": "finance_mcp.builtin:skill/zh.yaml"},
    )
    modules = (components, steps)


def main():
    run_cli(FinanceMcpApp)
