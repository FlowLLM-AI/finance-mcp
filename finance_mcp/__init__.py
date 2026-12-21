"""Finance MCP application and lightweight data contracts."""

from typing import TYPE_CHECKING

from ._version import __version__
from .builtin import load_skill

if TYPE_CHECKING:
    from .app import FinanceMcpApp
    from .components.tushare.store import Market, Snapshot

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__", "load_skill"]


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))


def __getattr__(name: str):
    # Embedded providers need neither the application nor a local store.
    if name in {"Market", "Snapshot"}:
        from .components.tushare import store

        return getattr(store, name)
    if name == "FinanceMcpApp":
        from .app import FinanceMcpApp

        return FinanceMcpApp
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
