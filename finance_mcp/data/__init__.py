"""Portable connector contracts, version identity and time windows."""

from .base import BaseDataConnector, Conflict
from .identity import ResourceKey, content_revision, unseen
from .models import (
    Checkpoint,
    CleanupRequest,
    CleanupResult,
    CollectRequest,
    FetchRequest,
    Page,
    PageCommit,
    Resource,
    RunEvent,
    RunMetadata,
    SavedResource,
    Window,
)
from .ports import EventHook, Ports, RunStore, StorageOp
from .windows import iter_windows

__all__ = [
    "BaseDataConnector",
    "Checkpoint",
    "CleanupRequest",
    "CleanupResult",
    "CollectRequest",
    "Conflict",
    "EventHook",
    "FetchRequest",
    "Page",
    "PageCommit",
    "Ports",
    "Resource",
    "ResourceKey",
    "RunEvent",
    "RunMetadata",
    "RunStore",
    "SavedResource",
    "StorageOp",
    "Window",
    "content_revision",
    "iter_windows",
    "unseen",
]
