"""Common request models, authorization and per-batch validation."""

from datetime import date
from typing import Literal

from flowllm import FlowError, Ref, Request
from pydantic import AwareDatetime, Field, field_validator

from ...components.tushare.api import CATALOG
from ...components.tushare.base import BaseTushare
from ..shared.collection import DataStep


class Selection(Request):
    dataset: str
    partition: str = "static"
    view: Literal["raw", "combined", "traded", "classified", "unambiguous", "consensus", "quality"] = "raw"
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

    @field_validator("day")
    @classmethod
    def calendar_day(cls, value):
        if value is not None:
            date.fromisoformat(value)
        return value

    @field_validator("datasets")
    @classmethod
    def distinct_datasets(cls, names):
        return list(dict.fromkeys(names))


class TushareStep(DataStep):
    tushare = Ref(BaseTushare)

    def skip_unconfigured_schedule(self, ctx):
        if self.tushare.configured:
            return False
        ctx.response.metadata["skipped"] = "missing_tushare_token"
        ctx.response.answer = ctx.values.get("tushare_results", [])
        return True

    def check(self, ctx, name):
        if name not in CATALOG or not ctx.caller.allows(ctx.execution["job"], target=name):
            raise FlowError("not_found")

    def validate(self, ctx, req, *, live):
        for name in req.datasets:
            self.check(ctx, name)
            if set(req.params) - set(CATALOG[name]["params"]):
                raise FlowError("invalid_request", f"Unexpected parameters for {name}")
            if CATALOG[name]["live"] != live:
                raise FlowError("invalid_request", "Wrong collection mode")

    def finish(self, ctx, results):
        response = ctx.response
        batch = ctx.values.setdefault("tushare_results", [])
        batch.extend(results)
        response.answer = batch
        failures = [item for item in batch if "error" in item]
        if failures:
            response.metadata["completed"] = [item for item in batch if "error" not in item]
            response.metadata["failures"] = failures
            raise FlowError("collection_failed", "One or more partitions failed")
