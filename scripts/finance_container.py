"""Start the local container without polling providers unless explicitly enabled."""

import os

from finance_mcp import FinanceMcpApp


def command() -> list[str]:
    collect = os.getenv("FINANCE_MCP_COLLECT", "0")
    if collect not in {"0", "1"}:
        raise SystemExit("FINANCE_MCP_COLLECT must be 0 or 1")
    args = ["finance-mcp", "start", "service.host=0.0.0.0"]
    if collect == "0":
        schedules = FinanceMcpApp.plan({}, managed=True).config.schedules
        args.extend(f"schedules.{name}.enabled=false" for name in schedules)
    return args


if __name__ == "__main__":
    argv = command()
    os.execvp(argv[0], argv)
