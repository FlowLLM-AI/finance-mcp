"""Check documented commands and deployment files without starting a service or executing examples."""

import asyncio
import re
import shlex
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from reme.app.config import parse

from finance_mcp import FinanceMcpApp

ROOT = Path(__file__).resolve().parents[2]
OPERATIONS = ROOT / "docs/examples/operations.yaml"


def check_command(app, command):
    name, *args = shlex.split(command)
    if name in {"plugin", "daemon"}:
        return
    if name in {"start", "config"}:
        options = parse(args[1:] if name == "config" else args, deployment=True)
        if "config" not in options:
            FinanceMcpApp.plan(options, managed=True)
        return
    config = app.config
    if name == "run":
        # A local command only sees the plugins and overrides it selects.
        launch = []
        while args and "=" in args[0]:
            launch.append(args.pop(0))
        options = parse(launch, deployment=True)
        if options.get("config") == OPERATIONS.name:
            options["config"] = str(OPERATIONS)
        config = FinanceMcpApp.plan(options, managed=False).config
        name, *args = args
    job = config.jobs.get(name)
    if not job or not job.enabled or not job.expose:
        raise ValueError(f"{name} is unavailable for this command")
    app.job_manager.jobs[name].parse(parse([arg for arg in args if arg != "--json"]))


async def check_examples(directory: Path) -> None:
    paths = [
        *ROOT.glob("README*.md"),
        *ROOT.glob("CONTRIBUTING*.md"),
        *(ROOT / "docs").rglob("*.md"),
    ]
    application = FinanceMcpApp(
        config=str(OPERATIONS),
        workspace={"root": str(directory / "workspace")},
    )
    async with application as app:
        for path in paths:
            body = path.read_text(encoding="utf-8")
            try:
                for command in re.findall(r"^finance-mcp (.+)$", body.replace("\\\n", " "), re.MULTILINE):
                    check_command(app, command)
                for block in re.findall(r"^```yaml\n(.*?)^```", body, re.MULTILINE | re.DOTALL):
                    # Plugin excerpts show only individual definitions. Deployment examples inherit a preset.
                    if {"extends", "jobs", "schedules"} & yaml.safe_load(block).keys():
                        sample = directory / "example.yaml"
                        sample.write_text(block, encoding="utf-8")
                        FinanceMcpApp.plan({"config": str(sample)}, managed=True)
            except Exception as exc:
                raise ValueError(f"Invalid example in {path.relative_to(ROOT)}: {exc}") from exc


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        asyncio.run(check_examples(Path(tmp)))
