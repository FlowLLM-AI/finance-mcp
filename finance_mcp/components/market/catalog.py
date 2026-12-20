"""Market dataset definitions shared with the website."""

import json
from dataclasses import dataclass
from importlib.resources import files

SOURCES = json.loads(
    files("finance_mcp.components.market").joinpath("catalog.json").read_text(encoding="utf-8")
)


@dataclass(frozen=True)
class Dataset:
    symbols: tuple[str, ...]
    frequency: str
    unit: str
    key: str
    zone: str
    live: bool = False


CATALOG = {
    name: Dataset(
        tuple(spec["symbols"]), spec["frequency"], spec["unit"], spec["key"], spec["zone"], spec["live"]
    )
    for name, spec in SOURCES.items()
}
