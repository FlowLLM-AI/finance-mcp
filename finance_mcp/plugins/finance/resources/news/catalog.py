"""News and calendar definitions shared with the website."""

import json
from importlib.resources import files

SOURCES = json.loads(
    files("finance_mcp.plugins.finance.resources.news").joinpath("catalog.json").read_text(encoding="utf-8")
)
