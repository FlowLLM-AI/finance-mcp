"""Inspect local Tushare partitions without starting a service or requesting any data."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from finance_mcp.core.dates import SHANGHAI

from ..data import Market
from .reports import save_fund_gaps
from .runner import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--fund-gaps", action="store_true", help="Scan fund symbols across the daily archive")
    scope.add_argument("--day", help="Audit one YYYYMMDD instead of the scheduled two sessions")
    parser.add_argument(
        "--full", action="store_true", help="Also inspect premarket, live minutes and US daily conflicts"
    )
    args = parser.parse_args()
    store = Market(args.root)
    if args.fund_gaps:
        if args.full:
            parser.error("--fund-gaps cannot be combined with --full")
        result = save_fund_gaps(store, args.output)
    else:
        result = run(store, args.output, datetime.now(SHANGHAI), args.day, full=args.full)
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "incomplete" else 0


if __name__ == "__main__":
    raise SystemExit(main())
