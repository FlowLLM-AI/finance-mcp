"""Search interface and the built-in DashScope provider."""

from .base import BaseSearch
from .dashscope import DashscopeSearch

__all__ = ["BaseSearch", "DashscopeSearch"]
