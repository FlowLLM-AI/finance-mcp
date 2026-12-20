"""News query modes and per-source access checks."""

from datetime import date

from flowllm import FlowError
from pydantic import AwareDatetime, Field, model_validator

from ...components.news.catalog import SOURCES
from ...components.news.store import Archive
from ..shared.date_range import DateRange


class NewsQuery(DateRange):
    source: str
    consumer: str | None = Field(None, min_length=1, max_length=128)
    cursor: str | None = Field(None, pattern=r"^(?:[0-9]{8}:[0-9]{1,12})?$")
    as_of: AwareDatetime | None = None
    scheduled_day: date | None = None
    limit: int = Field(50, gt=0, le=2000, strict=True)

    @model_validator(mode="after")
    def check_mode(self):
        if self.scheduled_day and (self.days or self.start or not self.source.endswith("_calendar")):
            raise ValueError("Use scheduled_day for calendar sources only")
        if (self.consumer or self.cursor is not None) and (
            self.start
            or self.days
            or self.scheduled_day
            or self.as_of
            or (self.consumer and self.cursor is not None)
        ):
            raise ValueError("Choose a historical query, consumer, or cursor")
        return self


def allowed(ctx, key):
    return key in SOURCES and ctx.caller.allows(ctx.execution["job"], target=key)


def archive(ctx, key):
    if not allowed(ctx, key):
        raise FlowError("not_found")
    return Archive(ctx.app.paths.resource / "news", key)
