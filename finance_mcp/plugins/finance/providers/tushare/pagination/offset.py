from hashlib import sha256

from .base import BasePages, PageBoundaryChanged


class OffsetPages(BasePages):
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
