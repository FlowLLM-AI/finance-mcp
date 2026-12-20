"""Shared on-disk boundaries for market and news collections."""

import asyncio
import fcntl
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flowllm import FlowError

from ..utils.files import lock_directory

SHANGHAI = ZoneInfo("Asia/Shanghai")


def checked(root: Path, *parts) -> Path:
    path = root.joinpath(*parts)
    if path.resolve() != path or not path.is_relative_to(root):
        raise FlowError("invalid_path")
    return path


def clock(ctx):
    due = ctx.execution.get("scheduled_at")
    return datetime.fromisoformat(due).astimezone(SHANGHAI) if due else datetime.now(SHANGHAI)


@asynccontextmanager
async def collecting(folder: Path):
    """Serialize upstream requests per target across workers, without blocking the event loop."""
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True, mode=0o700)
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.1)
        yield
    finally:
        os.close(fd)


def observe(root, job, started, result):
    folder = checked(root, ".observations")
    record = {
        "job": job,
        "started": started.isoformat(),
        "finished": datetime.now(SHANGHAI).isoformat(),
        **result,
    }
    with (
        lock_directory(folder),
        checked(folder, f"{started.date()}.jsonl").open("a", encoding="utf-8") as stream,
    ):
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def finish(ctx, results):
    ctx.response.answer = results
    failures = [r for r in results if "error" in r]
    if not failures:
        return
    ctx.response.metadata["failures"] = failures
    # An unavailable feed must not keep the scheduler stuck in its startup loop.
    if ctx.execution["phase"] == "init":
        return
    if len(results) == 1:
        raise FlowError(failures[0]["error"], retryable=failures[0]["retryable"])
    ctx.response.metadata["completed"] = [r for r in results if "error" not in r]
    raise FlowError("collection_failed", retryable=any(r["retryable"] for r in failures))
