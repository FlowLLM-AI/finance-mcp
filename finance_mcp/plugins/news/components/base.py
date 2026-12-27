"""One configured provider for a catalogued source."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from reme.app import BaseComponent

from ..resources.catalog import SOURCES


@dataclass(frozen=True)
class NewsWindow:
    start: datetime | None
    end: datetime
    recent: dict | None = None


class BaseNews(BaseComponent, ABC):
    component_type = "news"
    supports_history = False

    @property
    def key(self) -> str:
        """The catalog key stays local even when the application qualifies a shared component name."""
        return self.name.rsplit(".", 1)[-1]

    async def _start(self):
        if self.key not in SOURCES or self.supports_history != SOURCES[self.key]["history"]:
            raise ValueError(f"Incompatible history support for {self.name}")

    @abstractmethod
    async def fetch(self, window: NewsWindow) -> list[dict]:
        """Return normalized rows. The caller owns archive and cursor updates."""
