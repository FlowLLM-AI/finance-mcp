"""Scheduling, observations and partial failures for collection Steps."""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Generic, TypeVar

from flowllm import BaseComponent, BaseStep, FlowError, Request, Settings

from ...utils.dates import SHANGHAI
from ...utils.files import StorageError, checked, lock_directory

T = TypeVar("T", bound=Request)


C = TypeVar("C", bound=BaseComponent)


class DataStep(BaseStep, ABC):
    supports_targets = True

    async def execute(self, ctx):
        try:
            await self.run(ctx)
        except StorageError as error:
            raise FlowError(error.code) from error

    @abstractmethod
    async def run(self, ctx) -> None:
        """Execute an authorized operation with storage errors mapped at the boundary."""


async def providers(ctx, base: type[C], names) -> dict[str, C]:
    """Resolve the whole authorized batch before the first upstream call."""
    kind = base.component_type
    configured = ctx.app.graph.names(kind)
    result = {}
    for key in dict.fromkeys(names):
        if key not in configured:
            raise FlowError("not_found")
        instance = await ctx.app.graph.get(kind, key)
        if not isinstance(instance, base):
            raise FlowError("invalid_config", f"Expected {base.__name__} for {kind}.{key}")
        result[key] = instance
    return result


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
