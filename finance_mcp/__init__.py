"""Keep the application and archive lazy for standalone data providers."""

from typing import TYPE_CHECKING

from ._version import __version__
from .builtin import load_skill

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__", "load_skill"]

if TYPE_CHECKING:
    from .core.application import FinanceMcpApp
    from .plugins.tushare.data.store import Market, Snapshot
else:

    def __getattr__(name: str):
        if name in {"Market", "Snapshot"}:
            from .plugins.tushare.data import store

            return getattr(store, name)
        if name == "FinanceMcpApp":
            from .core.application import FinanceMcpApp

            return FinanceMcpApp
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))
