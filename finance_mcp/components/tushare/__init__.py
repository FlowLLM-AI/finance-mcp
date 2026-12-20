"""Expose the component without initializing the application for snapshot readers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .component import Tushare

__all__ = ["Tushare"]


def __getattr__(name: str):
    if name == "Tushare":
        from .component import Tushare

        return Tushare
    raise AttributeError(name)
