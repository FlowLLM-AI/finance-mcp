"""Keep the application and archive lazy for standalone data providers."""

from ._exports import __dir__ as __dir__
from ._exports import __getattr__ as __getattr__
from ._version import __version__
from .core import load_skill

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__", "load_skill"]  # pyright: ignore[reportUnsupportedDunderAll]
