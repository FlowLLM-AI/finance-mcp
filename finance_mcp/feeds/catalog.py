"""Public, static source definitions shared with the documentation build."""

import json
from importlib.resources import files

_sources = json.loads(files("finance_mcp.feeds").joinpath("sources.json").read_text(encoding="utf-8"))
NEWS = _sources["news"]
MARKET = _sources["market"]
