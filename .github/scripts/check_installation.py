"""Check the installed distribution from outside the checkout, before installing dev tools."""

from importlib.resources import files
from pathlib import Path

from flowllm.config import read_config

from finance_mcp import FinanceMcpApp, load_skill

SOURCE = Path(__file__).resolve().parents[2] / "finance_mcp"


def main() -> None:
    installed = files("finance_mcp")
    configs = list((SOURCE / "builtin/config").glob("*.yaml"))
    skills = SOURCE / "builtin/skills"
    for language, directory in (("en", "finance-mcp"), ("zh", "finance-mcp_zh")):
        bundled = installed.joinpath("builtin", "skills", directory)
        if {item.name for item in bundled.iterdir()} != {"SKILL.md"}:
            raise ValueError(f"Expected only SKILL.md in {directory}")
        body = (skills / directory / "SKILL.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
        if load_skill(language) != body.strip():
            raise ValueError(f"Incorrect bundled skill for {language}")
    for path in (
        SOURCE / "py.typed",
        SOURCE / "components/tushare/catalog.yaml",
        SOURCE / "components/market/catalog.json",
        SOURCE / "components/news/catalog.json",
        *configs,
        *skills.glob("*/SKILL.md"),
    ):
        relative = path.relative_to(SOURCE)
        if installed.joinpath(*relative.parts).read_bytes() != path.read_bytes():
            raise ValueError(f"Installed resource differs from source: {relative}")

    settings = FinanceMcpApp.plan({}, managed=True).config
    jobs = {name: job for path in configs for name, job in read_config(path)["jobs"].items()}
    if not jobs:
        raise ValueError("Expected application jobs in the default configuration")
    for name, job in jobs.items():
        if settings.jobs[name].enabled != job.get("enabled", True):
            raise ValueError(f"Unexpected default state for job: {name}")
    schedules = {name for path in configs for name in read_config(path)["schedules"]}
    if not schedules or schedules != settings.schedules.keys():
        raise ValueError("Unexpected collection schedules in the installed configuration")
    for name, timer in settings.schedules.items():
        if not timer.enabled or not settings.jobs[timer.job].enabled:
            raise ValueError(f"Schedule must be enabled by default: {name}")
        if timer.init_job and not settings.jobs[timer.init_job].enabled:
            raise ValueError(f"Startup job must be enabled by default: {name}")


if __name__ == "__main__":
    main()
