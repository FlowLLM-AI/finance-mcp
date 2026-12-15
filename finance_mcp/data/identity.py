"""Identify exact versions of records across overlapping feed pages."""

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from hashlib import sha256


def content_revision(content: str | bytes) -> str:
    """Return the SHA-256 hex digest of raw bytes or UTF-8 text."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    if not isinstance(content, bytes):
        raise TypeError("content must be str or bytes")
    return sha256(content).hexdigest()


@dataclass(frozen=True, slots=True)
class ResourceKey:
    """An immutable record version within one connector instance."""

    connector: str
    source_id: str
    revision: str

    def __post_init__(self) -> None:
        for name in ("connector", "source_id", "revision"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

    def digest(self) -> str:
        """Hash the compact UTF-8 JSON array of the three fields in order."""
        fields = [self.connector, self.source_id, self.revision]
        return content_revision(json.dumps(fields, ensure_ascii=False, separators=(",", ":")))


def unseen(items: Iterable[ResourceKey], *, known: Iterable[ResourceKey] = ()) -> Iterator[ResourceKey]:
    """Yield each new version once in input order, without modifying known."""
    seen = set(known)
    for item in items:
        if item not in seen:
            seen.add(item)
            yield item
