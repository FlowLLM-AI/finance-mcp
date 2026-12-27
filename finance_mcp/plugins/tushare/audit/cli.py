"""Inspect local Tushare partitions without starting a service or requesting any data."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from finance_mcp.core.dates import SHANGHAI

from ..data.store import Market
from .runner import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--day", help="Audit one YYYYMMDD instead of the scheduled two sessions")
    parser.add_argument(
        "--full", action="store_true", help="Also inspect premarket, live minutes and US daily conflicts"
    )
    args = parser.parse_args()
    result = run(Market(args.root), args.output, datetime.now(SHANGHAI), args.day, full=args.full)
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "incomplete" else 0


if __name__ == "__main__":
    raise SystemExit(main())
