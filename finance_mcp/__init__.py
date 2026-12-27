"""Keep the application and archive lazy for standalone data providers."""

from typing import TYPE_CHECKING

from ._version import __version__
from .builtin import load_skill

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__", "load_skill"]

if TYPE_CHECKING:
    from .components.tushare.store import Market, Snapshot
    from .core.application import FinanceMcpApp
else:

    def __getattr__(name: str):
        if name in {"Market", "Snapshot"}:
            from .components.tushare import store

            return getattr(store, name)
        if name == "FinanceMcpApp":
            from .core.application import FinanceMcpApp

            return FinanceMcpApp
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))
