"""Keep the application and archive lazy for standalone data providers."""

from typing import TYPE_CHECKING

from ._version import __version__
from .core import load_skill
from .core.exports import __dir__ as __dir__
from .core.exports import __getattr__ as __getattr__

if TYPE_CHECKING:
    from .core.application import FinanceMcpApp
    from .plugins.finance.data.tushare import Market, Snapshot

__all__ = ["FinanceMcpApp", "Market", "Snapshot", "__version__", "load_skill"]
