"""Common request models, authorization and per-batch validation."""

import json
import os
from datetime import datetime
from hashlib import sha256
from typing import Literal

from flowllm import BaseStep, FlowError, Ref, Request
from pydantic import AwareDatetime, Field

from ...components import Tushare
from ...components.tushare.api import API_REGISTRY, CATALOG
from ...components.tushare.store import SHANGHAI, partition_key


def partition(name, day, params):
    spec = API_REGISTRY.get(name)
    if spec and spec.mode == "financial" and set(params) == {"ts_code"}:
        if not isinstance(params["ts_code"], str):
            raise ValueError("Financial downloads require one ts_code")
        return partition_key(name, params["ts_code"])
    base = "static" if spec and spec.mode == "static" else day
    if not params:
        return base
    suffix = sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    return f"{base}-{suffix}"


class Selection(Request):
    dataset: str
    partition: str = "static"
    view: Literal["raw", "combined", "traded", "classified", "unambiguous", "quality"] = "raw"
    reference_as_of: AwareDatetime | None = None


class Query(Selection):
    allow_conflicts: bool = False
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=2000)
    columns: list[str] | None = None


class Batch(Request):
    datasets: list[str] = Field(min_length=1)
    day: str | None = Field(default=None, pattern=r"^[0-9]{8}$")
    days: int = Field(default=1, ge=1, le=3660)
    params: dict[str, str | int | float | bool | list[str] | list[int]] = Field(default_factory=dict)


class MarketStep(BaseStep):
    tushare = Ref(Tushare)

    def skip_unconfigured_schedule(self):
        if os.getenv("TUSHARE_TOKEN"):
            return False
        self.context.response.metadata["skipped"] = "missing_tushare_token"
        self.context.response.answer = []
        return True

    def check(self, name):
        ctx = self.context
        if name not in CATALOG or not ctx.caller.allows(ctx.execution["job"], target=name):
            raise FlowError("not_found")

    def validate(self, req, *, live):
        for name in req.datasets:
            self.check(name)
            if set(req.params) - set(CATALOG[name]["params"]):
                raise FlowError("invalid_request", f"Unexpected parameters for {name}")
            if CATALOG[name]["live"] != live:
                raise FlowError("invalid_request", "Wrong collection mode")

    def clock(self):
        due = self.context.execution.get("scheduled_at")
        return datetime.fromisoformat(due).astimezone(SHANGHAI) if due else datetime.now(SHANGHAI)

    def finish(self, results):
        response = self.context.response
        response.answer = results
        failures = [item for item in results if "error" in item]
        if failures:
            response.metadata["failures"] = failures
            raise FlowError("collection_failed", "One or more partitions failed")
