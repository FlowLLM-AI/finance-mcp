"""Connector contracts and component bases. Models do not require framework startup."""

from importlib import import_module
from typing import TYPE_CHECKING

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
)
from .windows import TimeWindowRequest, Window, WindowFetchRequest, WindowPage, iter_windows

if TYPE_CHECKING:
    from .base import BaseConnector
    from .journal import JournalRunStore
    from .storage import LocalStorageOp
    from .time_window import TimeWindowConnector

__all__ = [
    "BaseConnector",
    "Checkpoint",
    "CleanupRequest",
    "CleanupResult",
    "CollectRequest",
    "FetchRequest",
    "JournalRunStore",
    "LocalStorageOp",
    "Page",
    "PageCommit",
    "Resource",
    "ResourceKey",
    "RunEvent",
    "RunMetadata",
    "SavedResource",
    "TimeWindowConnector",
    "TimeWindowRequest",
    "Window",
    "WindowFetchRequest",
    "WindowPage",
    "content_revision",
    "iter_windows",
    "unseen",
]


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))


def __getattr__(name: str):
    # Keep model imports independent of FlowLLM and the local filesystem backend.
    modules = {
        "BaseConnector": "base",
        "JournalRunStore": "journal",
        "LocalStorageOp": "storage",
        "TimeWindowConnector": "time_window",
    }
    if name not in modules:
        raise AttributeError(name)
    return getattr(import_module(f".{modules[name]}", __name__), name)
