"""Append one non-sensitive observation to the domain's daily log."""

import json
from datetime import datetime
from pathlib import Path

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import checked, lock_directory


def observe(root: Path, started: str, result: dict) -> None:
    folder = checked(root, ".observations")
    record = {"started": started, "finished": datetime.now(SHANGHAI).isoformat(), **result}
    record.pop("params", None)
    with (
        lock_directory(folder),
        checked(folder, started[:10] + ".jsonl").open("a", encoding="utf-8") as stream,
    ):
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
