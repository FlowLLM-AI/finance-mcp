"""Check the installed distribution from outside the checkout, before installing dev tools."""

from importlib.resources import files
from pathlib import Path

from flowllm.config import read_config

from finance_mcp import FinanceMcpApp

SOURCE = Path(__file__).resolve().parents[2] / "finance_mcp"


def main() -> None:
    installed = files("finance_mcp")
    configs = list((SOURCE / "builtin/config").glob("*.yaml"))
    skill = SOURCE / "builtin/skills/finance-mcp"
    for path in (
        SOURCE / "py.typed",
        SOURCE / "components/tushare/catalog.yaml",
        SOURCE / "feeds/sources.json",
        *configs,
        skill / "SKILL.md",
        *(skill / "references").rglob("*.md"),
    ):
        relative = path.relative_to(SOURCE)
        if installed.joinpath(*relative.parts).read_bytes() != path.read_bytes():
            raise ValueError(f"Installed resource differs from source: {relative}")

    _, settings, _ = FinanceMcpApp.plan({}, managed=True)
    jobs = {name: job for path in configs for name, job in read_config(path)["jobs"].items()}
    if not jobs:
        raise ValueError("Expected application jobs in the default configuration")
    for name, job in jobs.items():
        if settings.jobs[name].enabled != job.get("enabled", True):
            raise ValueError(f"Unexpected default state for job: {name}")
        if job.get("backend") == "cron" and not settings.jobs[name].enabled:
            raise ValueError(f"Scheduled job must be enabled by default: {name}")


if __name__ == "__main__":
    main()
