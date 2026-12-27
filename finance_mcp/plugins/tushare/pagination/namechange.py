from datetime import date
from itertools import pairwise

from .base import BasePages


class NamechangePages(BasePages):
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
