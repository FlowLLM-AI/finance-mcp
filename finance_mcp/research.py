"""Submit typed work to the owning application's FlowLLM daemon."""

import hashlib
import json
import os
from pathlib import Path

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field

from .tushare import Market

__all__ = ["Submit"]


def market(workspace):
    return Market(Path(os.environ.get("FINANCE_WORKSPACE") or workspace.parent / "finance") / "tushare")


class Run(Request):
    task: str
    args: dict = Field(default_factory=dict)
    request_key: str | None = Field(default=None, min_length=1, max_length=128)


async def submit(ctx, name, args, request_key=None):
    if ctx.app.daemon is None:
        raise FlowError("daemon_unavailable", "Run with a managed service")
    task = ctx.app.registry.backends("task").get(name)
    if not task or not ctx.caller.allows(ctx.execution["job"], target=name):
        raise FlowError("not_found")
    data = task.input_model.model_validate(args).model_dump(mode="json")
    key = request_key or hashlib.sha256(json.dumps([name, data], sort_keys=True).encode()).hexdigest()
    return await ctx.app.daemon.submit(name, data, key, caller=ctx.caller)


@register("submit_research")
class Submit(BaseStep):
    input_model = Run

    async def execute(self):
        ctx = self.context
        req = ctx.request
        ctx.response.answer = await submit(
            ctx, req.task, req.args, req.request_key or ctx.execution["execution_id"]
        )
