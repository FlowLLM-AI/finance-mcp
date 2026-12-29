"""Configured news providers."""

from .base import BaseNews
from .cls import ClsNews
from .rolling import CalendarNews, HkmaNews, RollingNews, RssNews

__all__ = ["BaseNews", "CalendarNews", "ClsNews", "HkmaNews", "RollingNews", "RssNews"]
