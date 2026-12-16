"""Time windows for historical data requests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

from pydantic import AwareDatetime, Field, model_validator

from .models import CollectRequest, Model, Resource, RunEvent, RunMetadata

Window = tuple[AwareDatetime, AwareDatetime]


class TimeWindowRequest(CollectRequest):
    mode: str = Field(default="incremental", pattern=r"^(incremental|backfill)$")
    start: AwareDatetime
    end: AwareDatetime
    rescan: bool = False
    page_limit: int = Field(default=2000, gt=0)
    max_bytes: int = Field(default=512 * 1024 * 1024, gt=0)
    deadline_seconds: float = Field(default=3600, gt=0, allow_inf_nan=False)
    page_size: int = Field(default=1500, gt=0)

    @model_validator(mode="after")
    def valid_range(self):
        if self.start >= self.end:
            raise ValueError("empty range")
        return self


class WindowCursor(Model):
    anchor: AwareDatetime | None = None
    covered: list[Window] = Field(default_factory=list)
    window: Window | None = None
    page_token: str | None = None
    target: Window | None = None
    next_start: AwareDatetime | None = None


class WindowFetchRequest(Model):
    window: Window
    anchor: AwareDatetime | None = None
    page_token: str | None = None
    limit: int = 1500


class WindowPage(Model):
    items: tuple[Resource, ...] = ()
    next_token: str | None = None
    has_more: bool = False
    complete_through: AwareDatetime | None = None
    gaps: list[Window] = Field(default_factory=list)


class WindowProgress(Model):
    covered: list[Window] = Field(default_factory=list)
    checked: Window | None = None


class WindowResult(RunMetadata):
    requested: Window
    covered: list[Window]
    gaps: list[Window]


class WindowEvent(RunEvent[WindowResult]):
    """Completion event with verified time coverage."""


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
