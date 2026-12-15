"""Check the application archives against the source version and optional release tag."""

import argparse
import re
from pathlib import Path
from runpy import run_path

from packaging.utils import parse_sdist_filename, parse_wheel_filename

ROOT = Path(__file__).resolve().parents[2]


def check(dist: Path, version: str, tag: str | None = None):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"Expected a three-part application version, got {version}")
    wheels = list(dist.glob("*.whl"))
    sources = list(dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sources) != 1:
        raise ValueError(f"Expected one wheel and one source archive in {dist}. Use a clean build directory.")

    for file, parse in ((wheels[0], parse_wheel_filename), (sources[0], parse_sdist_filename)):
        name, packaged, *_ = parse(file.name)
        # PEP 440 equality alone accepts extra trailing zeros.
        if name != "finance-mcp" or str(packaged) != version:
            raise ValueError(f"Expected finance-mcp {version}, got {file.name}")
    if tag is not None and tag.removeprefix("v") != version:
        raise ValueError(f"Release tag {tag} does not match application version {version}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="GitHub release tag, optionally prefixed with v")
    args = parser.parse_args()
    check(ROOT / "dist", run_path(str(ROOT / "finance_mcp/_version.py"))["__version__"], args.tag)
