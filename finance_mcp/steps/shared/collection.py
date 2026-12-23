"""Scheduling, observations and partial failures for collection Steps."""

import json
from datetime import datetime
from typing import Generic, TypeVar

from flowllm import FlowError, Request, Settings

from ...utils.dates import SHANGHAI
from ...utils.files import checked, lock_directory

T = TypeVar("T", bound=Request)


class FixedBatch(Settings, Generic[T]):
    batch: T


def resolve_batch(ctx, settings):
    """A fixed batch also applies at startup and on explicit calls to the internal job."""
    if isinstance(settings, FixedBatch):
        return settings.batch, True
    return ctx.request, False


def clock(ctx):
    due = ctx.execution.get("scheduled_at")
    return datetime.fromisoformat(due).astimezone(SHANGHAI) if due else datetime.now(SHANGHAI)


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


def failure(exc):
    return {"error": getattr(exc, "code", "storage_error"), "retryable": getattr(exc, "retryable", False)}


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
