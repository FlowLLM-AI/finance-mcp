"""Verify the package requests ReMe core while pip constraints pin only the distribution."""

import tomllib
from pathlib import Path
from runpy import run_path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def test_reme_core_constraint(capsys):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    (reme,) = (req for req in map(Requirement, project["dependencies"]) if req.name == "reme-ai")
    assert reme.extras == {"core"}
    (minimum,) = (spec.version for spec in reme.specifier if spec.operator == ">=")

    run_path(str(ROOT / ".github/scripts/minimum_dependencies.py"), run_name="__main__")
    constraints = capsys.readouterr().out.splitlines()
    assert f"{reme.name}=={minimum}" in constraints
    assert all(not Requirement(line).extras for line in constraints)
