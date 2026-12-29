"""Scheduling, observations and partial failures for collection Steps."""

from datetime import datetime

from reme_app import FlowError

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import commit

from ..data.observations import observe
from ..schema import FixedBatch


def by_key(providers):
    """Each batch must resolve a catalog key to exactly one provider."""
    result = {provider.name: provider for provider in providers}
    if len(result) != len(providers):
        raise FlowError("invalid_config", "Multiple providers for one catalog key")
    return result


def resolve_batch(ctx, settings):
    """A fixed batch also applies at startup and on explicit calls to the internal job."""
    if isinstance(settings, FixedBatch):
        return settings.batch, True
    return ctx.request, False


def clock(ctx):
    due = ctx.execution.get("scheduled_at")
    return datetime.fromisoformat(due).astimezone(SHANGHAI) if due else datetime.now(SHANGHAI)


async def record(ctx, root, started, result):
    await commit(observe, root, started.isoformat(), {"job": ctx.execution["job"], **result})


def failure(exc):
    return {"error": getattr(exc, "code", "storage_error"), "retryable": getattr(exc, "retryable", False)}


def finish(ctx, results):
    failures = [r for r in results if "error" in r]
    if not failures:
        return results
    ctx.metadata["failures"] = failures
    if len(results) == 1:
        raise FlowError(failures[0]["error"], retryable=failures[0]["retryable"])
    ctx.metadata["completed"] = [r for r in results if "error" not in r]
    raise FlowError("collection_failed", retryable=any(r["retryable"] for r in failures))
