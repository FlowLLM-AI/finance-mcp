"""Portable, JSON-serializable connector contracts. Times are timezone aware."""

import re
from datetime import UTC, datetime
from typing import Any, Generic, Literal, TypeVar
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, SerializeAsAny, model_validator

from .identity import ResourceKey


def utcnow():
    return datetime.now(UTC)


def segment(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("invalid path segment")
    return value


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Cursor = dict[str, JsonValue]


class CollectRequest(Model):
    connector: str
    run_id: str = Field(default_factory=lambda: uuid4().hex)
    mode: str = "incremental"
    phase: Literal["manual", "init", "scheduled"] = "manual"
    trigger_id: str | None = None
    stream: str = "default"
    page_limit: int = Field(default=1, gt=0)
    max_bytes: int = Field(default=32 * 1024 * 1024, gt=0)
    deadline_seconds: float = Field(default=60, gt=0, allow_inf_nan=False)
    page_size: int = Field(default=100, gt=0)

    @model_validator(mode="after")
    def valid(self):
        segment(self.connector)
        segment(self.run_id)
        segment(self.mode)
        segment(self.stream)
        return self


class Checkpoint(Model):
    generation: int = Field(default=0, ge=0)
    cursor: Cursor | None = None


class FetchRequest(Model):
    collect: CollectRequest
    cursor: Cursor | None = None
    limit: int = Field(gt=0)


class Resource(Model):
    key: ResourceKey
    body: Any
    suffix: str = ".json"
    media_type: str = "application/json"
    published_at: AwareDatetime | None = None
    updated_at: AwareDatetime | None = None
    source_url: str | None = None
    replayable: bool = False


class SavedResource(Model):
    key: ResourceKey
    uri: str
    storage_version: str
    sha256: str
    size: int
    suffix: str
    media_type: str
    saved_at: AwareDatetime = Field(default_factory=utcnow)
    published_at: AwareDatetime | None = None
    updated_at: AwareDatetime | None = None
    replayable: bool = False


class Page(Model):
    items: tuple[Resource, ...] = ()
    next_cursor: Cursor | None = None
    has_more: bool = False
    progress: Cursor = Field(default_factory=dict)

    def committed(self) -> None:
        """Confirm any in-memory reader state after the durable commit."""


class PageCommit(Model):
    run_id: str
    stream: str
    refs: list[SavedResource]
    changes: list[str] = Field(default_factory=list)
    checkpoint: Checkpoint
    has_more: bool = False
    progress: Cursor = Field(default_factory=dict)


class RunMetadata(Model):
    run_id: str
    connector: str
    mode: str
    phase: str
    status: Literal["succeeded", "unchanged", "partial", "failed", "cancelled"]
    started_at: AwareDatetime
    finished_at: AwareDatetime = Field(default_factory=utcnow)
    has_more: bool = False
    pages: int
    created: int
    reused: int
    manifest: str
    error: dict | None = None


_Metadata = TypeVar("_Metadata", bound=RunMetadata)


class RunEvent(Model, Generic[_Metadata]):
    schema_version: int = 1
    type: str = "collection.finished"
    event_id: str
    metadata: SerializeAsAny[_Metadata]


class CleanupRequest(Model):
    dry_run: bool = True
    retention_days: int | None = Field(default=None, gt=0)
    limit: int = Field(default=100, gt=0, le=1000)


class CleanupResult(Model):
    candidates: list[str] = Field(default_factory=list)
    deleted: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    failed: list[str] = Field(default_factory=list)
