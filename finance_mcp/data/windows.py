"""Time windows for historical data requests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta


def iter_windows(start: datetime, end: datetime, step: timedelta) -> Iterator[tuple[datetime, datetime]]:
    """Split [start, end) into adjacent UTC windows of at most step elapsed time.

    Both endpoints must be timezone-aware. The last window is shortened
    when the requested interval is not a multiple of step.
    """
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError("start and end must be timezone-aware")
    if step <= timedelta(0):
        raise ValueError("step must be positive")
    left, stop = start.astimezone(UTC), end.astimezone(UTC)
    if stop < left:
        raise ValueError("end precedes start")
    while left < stop:
        right = left + min(step, stop - left)
        yield left, right
        left = right
