"""Portable, JSON-serializable connector contracts. Times are timezone aware."""

import re
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .identity import ResourceKey


def utcnow():
    return datetime.now(UTC)


def segment(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("invalid path segment")
    return value


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Window = tuple[AwareDatetime, AwareDatetime]


class CollectRequest(Model):
    connector: str
    run_id: str = Field(default_factory=lambda: uuid4().hex)
    mode: Literal["backfill", "incremental"] = "incremental"
    phase: Literal["manual", "init", "scheduled"] = "manual"
    start: AwareDatetime
    end: AwareDatetime
    stream: str = "default"
    page_limit: int = Field(default=2000, gt=0)
    max_bytes: int = Field(default=512 * 1024 * 1024, gt=0)
    deadline_seconds: int = Field(default=3600, gt=0)
    page_size: int = Field(default=1500, gt=0)
    rescan: bool = False

    @model_validator(mode="after")
    def valid(self):
        segment(self.connector)
        segment(self.run_id)
        if self.start >= self.end:
            raise ValueError("empty range")
        return self


class Checkpoint(Model):
    generation: int = 0
    anchor: AwareDatetime | None = None
    covered: list[Window] = Field(default_factory=list)
    page_token: str | None = None
    window: Window | None = None


class FetchRequest(Model):
    window: Window
    anchor: AwareDatetime | None = None
    page_token: str | None = None
    limit: int = 1500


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
    next_token: str | None = None
    has_more: bool = False
    complete_through: AwareDatetime | None = None
    gaps: list[Window] = Field(default_factory=list)


class PageCommit(Model):
    run_id: str
    stream: str
    refs: list[SavedResource]
    changes: list[str] = Field(default_factory=list)
    checkpoint: Checkpoint
    covered: list[Window] = Field(default_factory=list)


class RunMetadata(Model):
    run_id: str
    connector: str
    mode: str
    phase: str
    status: Literal["succeeded", "unchanged", "partial", "failed", "cancelled"]
    started_at: AwareDatetime
    finished_at: AwareDatetime = Field(default_factory=utcnow)
    requested: Window
    covered: list[Window]
    gaps: list[Window]
    pages: int
    created: int
    reused: int
    manifest: str
    error: dict | None = None


class RunEvent(Model):
    schema_version: int = 1
    type: str = "collection.finished"
    event_id: str
    metadata: RunMetadata


class CleanupRequest(Model):
    dry_run: bool = True
    retention_days: int | None = Field(default=None, gt=0)
    limit: int = Field(default=100, gt=0, le=1000)


class CleanupResult(Model):
    candidates: list[str] = Field(default_factory=list)
    deleted: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    failed: list[str] = Field(default_factory=list)
