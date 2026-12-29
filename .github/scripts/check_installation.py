"""Verify the wheel in an isolated installation without development dependencies."""

import sys
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path

import yaml

from finance_mcp import FinanceMcpApp, load_skill

SOURCE = Path(__file__).resolve().parents[2] / "finance_mcp"


def main() -> None:
    installed = files("finance_mcp")
    package = distribution("finance-mcp")
    sources = {
        path.relative_to(SOURCE)
        for pattern in ("*.py", "py.typed", "*.yaml", "*.json", "SKILL.md")
        for path in SOURCE.rglob(pattern)
    }
    packaged = {
        Path(path).relative_to("finance_mcp")
        for path in package.files or ()
        if path.parts[0] == "finance_mcp" and "__pycache__" not in path.parts
    }
    if diff := sources ^ packaged:
        raise ValueError(f"Installed package differs from source: {sorted(diff)}")
    for path in sources:
        if installed.joinpath(*path.parts).read_bytes() != (SOURCE / path).read_bytes():
            raise ValueError(f"Installed resource differs from source: {path}")

    for language, directory in (("en", "finance-mcp"), ("zh", "finance-mcp_zh")):
        bundled = installed.joinpath("builtin", "skills", directory)
        if {item.name for item in bundled.iterdir()} != {"SKILL.md"}:
            raise ValueError(f"Expected only SKILL.md in {directory}")
        body = bundled.joinpath("SKILL.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        if load_skill(language) != body.strip():
            raise ValueError(f"Incorrect bundled skill for {language}")

    plugins = {
        entry.name: entry.value for entry in package.entry_points if entry.group == "finance_mcp.plugins"
    }
    builtin = FinanceMcpApp.plan({"plugins": []}, managed=True).config
    if "finance_mcp.plugins.finance" in sys.modules:
        raise ValueError("The application imported a plugin before selecting it")
    plan = FinanceMcpApp.plan({}, managed=True)
    if plugins != {"finance": "finance_mcp.plugins.finance"} or plan.config.plugins != ["finance"]:
        raise ValueError("Incorrect Finance MCP plugin registration")
    if plan.config.service.token_env != "FINANCE_MCP_TOKEN":
        raise ValueError("Unexpected service credential name")
    manifest = yaml.safe_load(
        installed.joinpath("plugins", "finance", "plugin.yaml").read_text(encoding="utf-8")
    )
    defaults = manifest["defaults"]
    registered = {
        backend.__module__
        for kind in (*defaults["components"], "step")
        for backend in plan.registry.backends(kind).values()
        if backend.__module__.startswith("finance_mcp.")
    }
    if registered != {f"finance_mcp.plugins.finance.{name}" for name in manifest["backends"]}:
        raise ValueError("Registered modules differ from plugin.yaml")
    if set(plan.config.jobs) != builtin.jobs.keys() | defaults["jobs"].keys():
        raise ValueError("Installed jobs differ from plugin.yaml")
    if plan.config.schedules.keys() != defaults["schedules"].keys():
        raise ValueError("Installed schedules differ from plugin.yaml")


if __name__ == "__main__":
    main()
