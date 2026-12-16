"""One invocation owns its provider session. Only the connector is shared."""

import json
from abc import ABC, abstractmethod
from typing import Literal

from flowllm import BaseStep, FlowError, Ref, Request
from pydantic import Field

from ...components.connector import (
    Resource,
    ResourceKey,
    TimeWindowConnector,
    WindowFetchRequest,
    WindowPage,
    content_revision,
)
from ...components.connector.base import Conflict


def revision(value):
    return content_revision(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    )


class Collect(Request):
    request_key: str | None = Field(
        default=None,
        pattern=r"\S",
        max_length=256,
        description="Reuse this key to retry the same request. Omit it to start a new run.",
    )
    mode: Literal["incremental", "backfill"] = "incremental"
    start: str | None = Field(default=None, min_length=1)
    end: str | None = Field(default=None, min_length=1)
    days: int | None = Field(default=None, gt=0, le=3660)
    rescan: bool = False


class WindowStep(BaseStep, ABC):
    input_model = Collect
    connector = Ref(TimeWindowConnector)
    backfill = False

    @property
    @abstractmethod
    def stream(self) -> str:
        """Stable dataset identifier within the configured connector instance."""

    def boundary(self, t):
        return t.replace(microsecond=0)

    def resource(self, source_id, body, published_at):
        key = ResourceKey(self.connector.name, source_id, revision(body))
        return Resource(key=key, body=body, published_at=published_at)

    @abstractmethod
    async def fetch_window(self, request: WindowFetchRequest) -> WindowPage:
        """Read one half-open time window and identify any missing data."""

    async def _request(self, phase):
        ctx = self.context
        owner = ctx.caller.subject
        options: dict
        if phase == "manual":
            options = ctx.request.model_dump()
            signature = revision(options)
            key = options.pop("request_key") or ctx.execution["execution_id"]
        else:
            slot = ctx.execution.get("scheduled_at") or ctx.execution["execution_id"]
            mode = "backfill" if phase == "init" or self.backfill else "incremental"
            key = signature = revision([mode, slot])
            options = {"mode": mode, "trigger_id": str(slot)}
        if phase != "manual" or ctx.caller.protocol in {"http", "mcp"}:
            options["deadline_seconds"] = 40

        return await self.connector.prepare(
            run_id=revision([owner, self.connector.name, self.stream, phase, key])[:32],
            owner=owner,
            signature=signature,
            stream=self.stream,
            phase=phase,
            boundary=self.boundary,
            scope=ctx.caller,
            previous=ctx.values.get((self.connector.name, self.stream)),
            **options,
        )

    async def execute(self):
        ctx = self.context
        if not ctx.caller.allows(ctx.execution["job"], target=self.connector.name):
            raise FlowError("not_found")
        phase = ctx.execution["phase"]
        try:
            request = await self._request("manual" if phase == "call" else phase)
        except Conflict:
            raise FlowError("request_conflict") from None
        except ValueError:
            raise FlowError("invalid_request", "invalid collection options") from None
        if request is None:
            return
        ctx.response.metadata["run_id"] = request.run_id
        result = await self.connector.collect(request, scope=ctx.caller, fetch_window=self.fetch_window)
        if request.phase == "scheduled" and request.mode == "incremental":
            ctx.values[request.connector, request.stream] = request.end
        if result.status == "failed":
            retryable = bool(result.error and result.error.get("retryable"))
            ctx.response.fail(FlowError("collection_failed", retryable=retryable))
        ctx.response.answer = result.model_dump(mode="json")
