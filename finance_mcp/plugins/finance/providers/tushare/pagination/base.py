"""Keep only confirmed rows when advancing the provider offset."""

from abc import ABC, abstractmethod


class PageBoundaryChanged(ValueError):
    """The overlapping row moved while a paginated response was in flight."""


class BasePages(ABC):
    limit: int

    @abstractmethod
    def accept(self, items, columns, more) -> list:
        """Return confirmed rows and retain any boundary for the next page."""
