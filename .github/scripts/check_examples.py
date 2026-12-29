"""Check documented commands and deployment files without starting a service or executing examples."""

import asyncio
import re
import shlex
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from reme_app.services.cli import parse

from finance_mcp import FinanceMcpApp
from finance_mcp.plugins.finance.data.tushare.query.reader import PartitionView
from finance_mcp.plugins.finance.resources.tushare.api import CATALOG

ROOT = Path(__file__).resolve().parents[2]
OPERATIONS = ROOT / "docs/examples/operations.yaml"


def check_command(app, command):
    name, *args = shlex.split(command)
    if name in {"plugin", "daemon"}:
        return
    if name in {"start", "config"}:
        options = parse(args[1:] if name == "config" else args)
        if "config" not in options:
            FinanceMcpApp.plan(options, managed=True)
        return
    config = app.config
    if name == "run":
        # A local command only sees the plugins and overrides it selects.
        launch = []
        while args and "=" in args[0]:
            launch.append(args.pop(0))
        options = parse(launch)
        if options.get("config") == OPERATIONS.name:
            options["config"] = str(OPERATIONS)
        config = FinanceMcpApp.plan(options, managed=False).config
        name, *args = args
    job = config.jobs.get(name)
    if not job or not job.enabled or not job.expose:
        raise ValueError(f"{name} is unavailable for this command")
    request = app.job_manager.jobs[name].parse(parse([arg for arg in args if arg != "--json"]))
    if name in {"tushare_read", "tushare_coverage"}:
        # The request schema accepts a view name before checking its dataset and partition.
        view = PartitionView(request.dataset, request.partition, request.view, request.reference_as_of)
        if view.api not in CATALOG:
            raise ValueError(f"Unknown Tushare dataset: {request.dataset}")
        view.references(coverage=name == "tushare_coverage")


async def check_examples(directory: Path) -> None:
    paths = [
        *ROOT.glob("README*.md"),
        *ROOT.glob("CONTRIBUTING*.md"),
        *(ROOT / "docs").rglob("*.md"),
        *(ROOT / "finance_mcp/builtin/skills").glob("*/SKILL.md"),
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
                    # A deployment can select its plugins directly or inherit a preset.
                    config = yaml.safe_load(block)
                    if (
                        isinstance(config, dict)
                        and {"plugins", "extends", "jobs", "schedules"} & config.keys()
                    ):
                        sample = directory / "example.yaml"
                        sample.write_text(block, encoding="utf-8")
                        FinanceMcpApp.plan({"config": str(sample)}, managed=True)
            except Exception as exc:
                raise ValueError(f"Invalid example in {path.relative_to(ROOT)}: {exc}") from exc


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        asyncio.run(check_examples(Path(tmp)))
