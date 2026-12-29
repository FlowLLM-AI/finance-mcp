"""Verify the standalone framework pin in package metadata and pip constraints."""

import tomllib
from pathlib import Path
from runpy import run_path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def test_framework_constraint(capsys):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    dependencies = {req.name: req for req in map(Requirement, project["dependencies"])}
    assert {"reme-ai", "reme-engine", "flowllm"}.isdisjoint(dependencies)
    framework = dependencies["reme-app"]
    assert not framework.extras
    (pin,) = framework.specifier
    assert pin.operator == "=="

    run_path(str(ROOT / ".github/scripts/minimum_dependencies.py"), run_name="__main__")
    constraints = capsys.readouterr().out.splitlines()
    assert str(framework) in constraints
    assert all(not Requirement(line).extras for line in constraints)
