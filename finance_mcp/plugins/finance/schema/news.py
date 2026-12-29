"""Requests for news archives, change feeds and collection."""

from dataclasses import dataclass
from datetime import datetime, time

from pydantic import AwareDatetime, Field, model_validator
from reme_app import Request

from finance_mcp.core.dates import DAY, SHANGHAI

from .common import CalendarDay, DateRange


class NewsSelection(Request):
    source: str = Field(
        description="Source name from news_catalog.",
        json_schema_extra={"description_zh": "news_catalog 中的来源名。"},
    )
    limit: int = Field(
        50,
        gt=0,
        le=2000,
        strict=True,
        description="Maximum number of items.",
        json_schema_extra={"description_zh": "最多返回的条数。"},
    )


class NewsReadRequest(DateRange, NewsSelection):
    as_of: AwareDatetime | None = Field(
        None,
        description="Only revisions received by this time. Include a time zone.",
        json_schema_extra={"description_zh": "只查看此时已收到的修订。请注明时区。"},
    )
    scheduled_day: CalendarDay | None = Field(
        None,
        description="Calendar event date. Omit days, start and end.",
        json_schema_extra={"description_zh": "日历事件日期。不能同时指定 days、start 或 end。"},
    )

    @model_validator(mode="after")
    def check_mode(self):
        if self.scheduled_day and (self.days or self.start or not self.source.endswith("_calendar")):
            raise ValueError("Use scheduled_day for calendar sources only")
        return self


class NewsByCursor(NewsSelection):
    cursor: str = Field(
        pattern=r"^(?:[0-9]{8}:[0-9]{1,12})?$",
        description="Use an empty string to start or the last next_cursor to resume.",
        json_schema_extra={"description_zh": "从头读取传空字符串。续读传上次返回的 next_cursor。"},
    )


class NewsByConsumer(NewsSelection):
    consumer: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"\S",
        description="Reader whose stored position advances when items are returned.",
        json_schema_extra={"description_zh": "具名读者。返回数据时服务端更新该读者的进度。"},
    )


@dataclass(frozen=True)
class NewsWindow:
    start: datetime | None
    end: datetime
    recent: dict | None = None


class NewsDownloadRequest(DateRange):
    sources: list[str] = Field(min_length=1)

    @property
    def explicit(self) -> bool:
        return self.start is not None or self.days is not None

    def window(self, now: datetime, recent: dict | None) -> NewsWindow:
        if self.start and self.end:
            start = datetime.combine(self.start, time.min, SHANGHAI)
            end = min(now, datetime.combine(self.end, time.min, SHANGHAI))
            return NewsWindow(start, end)
        if self.days:
            day = now.date() - (self.days - 1) * DAY
            return NewsWindow(datetime.combine(day, time.min, SHANGHAI), now)
        return NewsWindow(None, now, recent)
