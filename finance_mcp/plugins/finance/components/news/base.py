"""One configured provider for a catalogued source."""

from abc import ABC, abstractmethod

from reme_app import BaseComponent

from finance_mcp.plugins.finance.resources.news.catalog import SOURCES
from finance_mcp.plugins.finance.schema import NewsWindow


class BaseNews(BaseComponent, ABC):
    component_type = "news"
    supports_history = False

    async def _start(self):
        if self.name not in SOURCES or self.supports_history != SOURCES[self.name]["history"]:
            raise ValueError(f"Incompatible history support for {self.name}")

    @abstractmethod
    async def fetch(self, window: NewsWindow) -> list[dict]:
        """Return normalized rows. The caller owns archive and cursor updates."""
