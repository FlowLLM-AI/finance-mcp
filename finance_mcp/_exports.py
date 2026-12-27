"""Resolve the application and archive types without loading them for standalone providers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import FinanceMcpApp
    from .components.tushare.store import Market, Snapshot

__all__ = ["FinanceMcpApp", "Market", "Snapshot"]


def __dir__() -> list[str]:
    import finance_mcp

    return sorted(vars(finance_mcp).keys() | set(__all__))


def __getattr__(name: str):
    if name in {"Market", "Snapshot"}:
        from .components.tushare import store

        return getattr(store, name)
    if name == "FinanceMcpApp":
        from .app import FinanceMcpApp

        return FinanceMcpApp
    raise AttributeError(f"module {__package__!r} has no attribute {name!r}")
