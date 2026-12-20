"""Finance MCP application and lightweight data contracts."""

from typing import TYPE_CHECKING

from ._version import __version__
from .components.tushare.store import Market, Snapshot

if TYPE_CHECKING:
    from .app import FinanceMcpApp

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__"]


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))


def __getattr__(name: str):
    # Readers can use Tushare snapshots without importing the application or FlowLLM.
    if name == "FinanceMcpApp":
        from .app import FinanceMcpApp

        return FinanceMcpApp
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
