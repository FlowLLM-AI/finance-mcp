"""Host components open per-call views without retaining caller permissions."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from flowllm import BaseComponent

from .models import Checkpoint, CollectRequest, PageCommit, Resource, RunEvent, RunMetadata, SavedResource


def summarize_run(request, initial, progress, **fields):
    return RunMetadata(**fields)


@dataclass(frozen=True)
class RunSchema:
    """The connector supplies the types and summary logic for its persisted runs."""

    request: type[CollectRequest] = CollectRequest
    event: type[RunEvent] = RunEvent
    summarize: Callable[..., RunMetadata] = summarize_run
    requires_delivery: bool = False


DEFAULT_SCHEMA = RunSchema()


class Resources(Protocol):
    async def put_if_absent(self, item: Resource) -> SavedResource: ...
    async def verify(self, saved: SavedResource) -> bool: ...
    async def delete_if_unchanged(self, saved: SavedResource) -> bool: ...


class Journal(Protocol):
    def run(self, request: CollectRequest) -> AbstractAsyncContextManager[RunMetadata | None]: ...
    async def load(self, stream: str) -> Checkpoint: ...
    async def commit_page(self, commit: PageCommit, *, expected: int) -> PageCommit: ...
    async def finish(self, metadata: RunMetadata, event: RunEvent) -> None: ...
    async def acknowledge(self, event_id: str, receipt: dict) -> None: ...
    async def delivery_failed(self, event_id: str, reason: str) -> None: ...
    async def claim_cleanup(self, trigger: str, every: int | None, interval: float) -> bool: ...
    async def expired(self, cutoff, limit: int) -> list[SavedResource]: ...
    async def deletable(self, key: str) -> bool: ...
    async def remove(self, saved: SavedResource, op: Resources) -> bool: ...


class StorageOp(BaseComponent, ABC):
    component_type = "storage_op"

    @abstractmethod
    def open(self, connector: str, scope) -> Resources: ...


class RunStore(BaseComponent, ABC):
    component_type = "run_store"

    @abstractmethod
    def open(self, connector: str, scope, schema: RunSchema = DEFAULT_SCHEMA) -> Journal: ...


class EventHook(BaseComponent, ABC):
    component_type = "event_hook"

    @abstractmethod
    async def deliver(self, event: RunEvent) -> dict: ...
