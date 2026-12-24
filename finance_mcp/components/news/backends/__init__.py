"""Configured news implementations for application discovery."""

from .cls import ClsNews
from .rolling import CalendarNews, HkmaNews, RssNews

__all__ = ["CalendarNews", "ClsNews", "HkmaNews", "RssNews"]
