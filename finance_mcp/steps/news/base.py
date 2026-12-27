"""News request models and configured provider scope."""

from datetime import date
from functools import cached_property

from pydantic import AwareDatetime, Field, model_validator
from reme.app import FlowError, Ref, Request

from ...components.news.base import BaseNews
from ...components.news.catalog import SOURCES
from ...components.news.store import Archive
from ..shared.collection import DataStep, by_key
from ..shared.date_range import DateRange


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


class NewsQuery(DateRange, NewsSelection):
    as_of: AwareDatetime | None = Field(
        None,
        description="Only revisions received by this time. Include a time zone.",
        json_schema_extra={"description_zh": "只查看此时已收到的修订。请注明时区。"},
    )
    scheduled_day: date | None = Field(
        None,
        description="Calendar event date. Omit days, start and end.",
        json_schema_extra={"description_zh": "日历事件日期。不能同时指定 days、start 或 end。"},
    )

    @model_validator(mode="after")
    def check_mode(self):
        if self.scheduled_day and (self.days or self.start or not self.source.endswith("_calendar")):
            raise ValueError("Use scheduled_day for calendar sources only")
        return self


class ByCursor(NewsSelection):
    cursor: str = Field(
        pattern=r"^(?:[0-9]{8}:[0-9]{1,12})?$",
        description="Use an empty string to start or the last next_cursor to resume.",
        json_schema_extra={"description_zh": "从头读取传空字符串。续读传上次返回的 next_cursor。"},
    )


class ByConsumer(NewsSelection):
    consumer: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"\S",
        description="Reader whose stored position advances when items are returned.",
        json_schema_extra={"description_zh": "具名读者。返回数据时服务端更新该读者的进度。"},
    )


class NewsStep(DataStep):
    providers = Ref(BaseNews, many=True)

    @cached_property
    def sources(self):
        return by_key(self.providers)

    def has_source(self, key):
        return key in SOURCES and key in self.sources

    def archive(self, ctx, key):
        if not self.has_source(key):
            raise FlowError("not_found")
        return Archive(ctx.app.paths.resource / "news", key)
