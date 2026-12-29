"""Check the installed distribution from outside the checkout, before installing dev tools."""

from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path

import yaml

from finance_mcp import FinanceMcpApp, load_skill

SOURCE = Path(__file__).resolve().parents[2] / "finance_mcp"


def main() -> None:
    installed = files("finance_mcp")
    manifests = {
        path: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in SOURCE.glob("plugins/*/plugin.yaml")
    }
    modules = [
        path.parent.joinpath(*name.split(".")).with_suffix(".py")
        for path, manifest in manifests.items()
        for name in manifest["backends"]
    ]
    skills = SOURCE / "builtin/skills"
    for language, directory in (("en", "finance-mcp"), ("zh", "finance-mcp_zh")):
        bundled = installed.joinpath("builtin", "skills", directory)
        if {item.name for item in bundled.iterdir()} != {"SKILL.md"}:
            raise ValueError(f"Expected only SKILL.md in {directory}")
        body = (skills / directory / "SKILL.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        if load_skill(language) != body.strip():
            raise ValueError(f"Incorrect bundled skill for {language}")
    for path in (
        SOURCE / "__init__.py",
        SOURCE / "__init__.pyi",
        SOURCE / "_exports.py",
        SOURCE / "py.typed",
        SOURCE / "plugins/tushare/resources/catalog.yaml",
        SOURCE / "plugins/market/resources/catalog.json",
        SOURCE / "plugins/news/resources/catalog.json",
        SOURCE / "builtin/config/default.yaml",
        *manifests,
        *modules,
        *skills.glob("*/SKILL.md"),
    ):
        relative = path.relative_to(SOURCE)
        if installed.joinpath(*relative.parts).read_bytes() != path.read_bytes():
            raise ValueError(f"Installed resource differs from source: {relative}")

    settings = FinanceMcpApp.plan({}, managed=True).config
    expected = {"news": (6, 2), "market": (10, 4), "tushare": (18, 13)}
    plugins = {
        entry.name: entry.value
        for entry in distribution("finance-mcp").entry_points
        if entry.group == "finance_mcp.plugins"
    }
    if plugins != {f"finance-{name}": f"finance_mcp.plugins.{name}" for name in expected}:
        raise ValueError("Incorrect Finance MCP plugin registration")
    if settings.service.token_env != "FINANCE_MCP_TOKEN":
        raise ValueError("Unexpected service credential name")
    if {path.parent.name for path in manifests} != expected.keys():
        raise ValueError("Unexpected set of bundled plugins")
    builtin = FinanceMcpApp.plan({"plugins": []}, managed=True).config
    expected_schedules = set()
    for path, manifest in manifests.items():
        domain = path.parent.name
        entry = f"finance-{domain}"
        isolated = FinanceMcpApp.plan({"plugins": [entry]}, managed=True)
        if set(isolated.plugins.loaded) != {entry}:
            raise ValueError(f"Expected only {entry} to load")
        registered = {
            backend.__module__
            for kind in (domain, "step")
            for backend in isolated.registry.backends(kind).values()
            if backend.__module__.startswith("finance_mcp.")
        }
        if registered != {f"{plugins[entry]}.{name}" for name in manifest["backends"]}:
            raise ValueError(f"Registered modules differ from {path}")
        defaults = manifest["defaults"]
        jobs, schedules = defaults["jobs"], defaults["schedules"]
        if set(isolated.config.jobs) != builtin.jobs.keys() | jobs.keys():
            raise ValueError(f"Single-plugin jobs differ from {path}")
        if isolated.config.schedules.keys() != schedules.keys():
            raise ValueError(f"Single-plugin schedules differ from {path}")
        if (len(jobs), len(schedules)) != expected[domain]:
            raise ValueError(f"Unexpected jobs or schedules in {path}")
        expected_schedules.update(schedules)
        for name, job in jobs.items():
            config = settings.jobs[name]
            if not config.enabled or config.expose != job.get("expose", True):
                raise ValueError(f"Unexpected default state for job: {name}")
    if diff := expected_schedules ^ settings.schedules.keys():
        raise ValueError(f"Installed schedules differ from the plugin manifests: {sorted(diff)}")
    for name, timer in settings.schedules.items():
        if not timer.enabled or not settings.jobs[timer.job].enabled:
            raise ValueError(f"Schedule must be enabled by default: {name}")
        if isinstance(timer.on_start, str) and not settings.jobs[timer.on_start].enabled:
            raise ValueError(f"Startup job must be enabled by default: {name}")


if __name__ == "__main__":
    main()
