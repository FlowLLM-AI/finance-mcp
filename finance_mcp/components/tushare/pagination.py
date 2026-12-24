"""Keep only confirmed rows when advancing the provider offset."""

from datetime import date
from hashlib import sha256
from itertools import pairwise


class PageBoundaryChanged(ValueError):
    """The overlapping row moved while a paginated response was in flight."""


class OffsetPages:
    """Re-read the last row to detect shifted results before joining pages."""

    limit = 1000

    def __init__(self):
        self.pending = []
        self.seen = set()

    def accept(self, items, columns, more):
        # A provider can alternate between pages while preserving the overlap.
        # Retain a fixed-size fingerprint per page, not a second copy of all rows.
        fingerprint = sha256(repr(items).encode()).digest()
        if fingerprint in self.seen:
            raise ValueError("Repeated page")
        if self.pending and items[0] != self.pending[0]:
            raise PageBoundaryChanged("Changed Tushare page boundary")
        self.seen.add(fingerprint)
        # A one-row page must advance, even if the provider reports more.
        if more and len(items) > 1:
            self.pending = items[-1:]
            return items[:-1]
        self.pending = []
        return items


class NamechangePages:
    """Only advance past complete effective dates. Ties can move between requests."""

    page_size = 900
    max_size = 3600

    def __init__(self):
        self.limit = self.page_size
        self.pending = []

    def accept(self, items, columns, more):
        index = columns.index("start_date")
        dates = [row[index] for row in items]
        for day in dates:
            if not isinstance(day, str) or len(day) != 8 or not day.isdigit():
                raise ValueError("Invalid namechange start_date")
            date.fromisoformat(day)
        if any(a < b for a, b in pairwise(dates)):
            raise ValueError("Expected descending namechange start_date")
        if self.pending and dates[0] != self.pending[0][index]:
            raise ValueError("Missing namechange boundary date")

        end = dates.index(dates[-1]) if more else len(items)
        if not end:
            if self.limit >= self.max_size:
                raise ValueError("Cannot fit a complete namechange date in one page")
            self.limit *= 2
            self.pending.extend(items)
            return []

        accepted = items[:end]
        if self.pending and not set(map(tuple, self.pending)).issubset(map(tuple, accepted)):
            raise ValueError("Missing namechange boundary records")
        self.pending = items[end:]
        self.limit = self.page_size
        return accepted
