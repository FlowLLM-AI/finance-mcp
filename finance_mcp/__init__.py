"""Finance MCP application and lightweight data contracts."""

from typing import TYPE_CHECKING

from ._version import __version__

if TYPE_CHECKING:
    from .app import FinanceMcpApp

__all__ = ["FinanceMcpApp", "__version__"]


def __dir__() -> list[str]:
    return sorted(globals().keys() | set(__all__))


def __getattr__(name: str):
    # Hosts can use connector models without importing the application or FlowLLM.
    if name == "FinanceMcpApp":
        from .app import FinanceMcpApp

        return FinanceMcpApp
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
