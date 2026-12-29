"""One configured provider for a catalogued source."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from reme_app import BaseComponent

from ..resources.catalog import SOURCES


@dataclass(frozen=True)
class NewsWindow:
    start: datetime | None
    end: datetime
    recent: dict | None = None


class BaseNews(BaseComponent, ABC):
    component_type = "news"
    supports_history = False

    async def _start(self):
        if self.name not in SOURCES or self.supports_history != SOURCES[self.name]["history"]:
            raise ValueError(f"Incompatible history support for {self.name}")

    @abstractmethod
    async def fetch(self, window: NewsWindow) -> list[dict]:
        """Return normalized rows. The caller owns archive and cursor updates."""
