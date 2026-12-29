"""Page strategies for Tushare queries."""

from .base import BasePages, PageBoundaryChanged
from .namechange import NamechangePages
from .offset import OffsetPages

__all__ = ["BasePages", "NamechangePages", "OffsetPages", "PageBoundaryChanged"]
