import asyncio
import json
from typing import Literal

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field, model_validator

from ..components.connector import source, sources
from ..data import Conflict, content_revision


class Collect(Request):
    connector: str
    request_key: str = Field(pattern=r"\S", max_length=256)
    mode: Literal["incremental", "backfill"] = "incremental"
    start: str | None = None
    end: str | None = None
    days: int | None = Field(default=None, gt=0, le=3660)
    rescan: bool = False

    @model_validator(mode="after")
    def validate_range(self):
        if (self.start is None) != (self.end is None) or self.start == "" or self.end == "":
            raise ValueError("pair start and end")
        if self.mode == "backfill" and bool(self.start) == bool(self.days):
            raise ValueError("specify days or start/end")
        if self.mode == "incremental" and any((self.start, self.end, self.days)):
            raise ValueError("incremental uses checkpoint")
        return self


@register("collect_step")
class CollectStep(BaseStep):
    input_model = Collect
    connector: str
    backfill = False

    async def execute(self):
        ctx = self.context
        phase = ctx.execution["phase"]
        if phase == "call":
            phase = "manual"
            args = ctx.request
            src = await source(ctx, args.connector)
        else:
            src = await source(ctx, self.connector)
            slot = ctx.execution.get("scheduled_at") or ctx.execution["execution_id"]
            mode = "backfill" if phase == "init" or self.backfill else "incremental"
            params = {}
            if mode == "backfill":
                window = await src.history_window(ctx.values.get("incremental_end"))
                if not window:
                    return
                params = {"start": window[0].isoformat(), "end": window[1].isoformat()}
            args = Collect(
                connector=src.name,
                request_key=f"{mode}/{src.stream}/{slot}",
                mode=mode,
                **params,
            )

        owner = ctx.caller.subject
        run_id = content_revision(json.dumps([owner, src.name, args.request_key]))[:32]
        signature = content_revision(args.model_dump_json())
        try:
            request = await asyncio.to_thread(src.store.reserved, run_id, owner, signature)
            if request is None:
                plan = await src.plan(args, run_id, phase)
                if phase != "manual" or ctx.caller.protocol in {"http", "mcp"}:
                    plan = plan.model_copy(update={"deadline_seconds": 40})
                request = await asyncio.to_thread(src.store.reserve, plan, owner, signature)
        except Conflict:
            raise FlowError("request_conflict") from None
        except ValueError:
            raise FlowError("invalid_request", "invalid collection interval") from None

        ctx.response.metadata["run_id"] = run_id
        result = await src.connector.collect(request, ports=src.ports)
        if phase == "scheduled" and request.mode == "incremental":
            ctx.values["incremental_end"] = request.end
        if result.status == "failed":
            retryable = bool(result.error and result.error.get("retryable"))
            ctx.response.fail(FlowError("collection_failed", retryable=retryable))
        ctx.response.answer = result.model_dump(mode="json")


class GetRun(Request):
    cursor: int | None = Field(default=None, ge=0)
    limit: int = Field(default=10, ge=1, le=100)
    run_id: str = Field(pattern=r"^[a-f0-9]{32}$")


@register("collection_get_step")
class CollectionGetStep(BaseStep):
    input_model = GetRun

    async def execute(self):
        ctx = self.context
        run_id = ctx.request.run_id
        async for src in sources(ctx):
            if not src.can_access_run(ctx.caller, run_id):
                continue
            event = src.store.result(run_id)
            if not event:
                ctx.response.answer = {
                    "run_id": run_id,
                    "state": "pending",
                }
            else:
                ctx.response.answer = {
                    "metadata": event.metadata.model_dump(mode="json"),
                    "delivery": src.store.delivery(event.event_id)["state"],
                }
            if ctx.request.cursor is not None:
                offset, limit = ctx.request.cursor, ctx.request.limit
                pages = await asyncio.to_thread(src.store.manifest, run_id, offset=offset, limit=limit + 1)
                ctx.response.answer["pages"] = [
                    {
                        "covered": page.model_dump(mode="json")["covered"],
                        "created": page.changes,
                        "count": len(page.refs),
                    }
                    for page in pages[:limit]
                ]
                ctx.response.answer["next_cursor"] = offset + limit if len(pages) > limit else None
            return
        raise FlowError("not_found")
