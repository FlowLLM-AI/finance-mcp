"""Calendar boundaries shared by the built-in data jobs."""

import re
from datetime import date

from pydantic import Field, field_validator, model_validator
from reme_app import Request


class DateRange(Request):
    days: int | None = Field(
        default=None,
        strict=True,
        gt=0,
        le=3660,
        description="Calendar days for news and daily prices, rolling 24-hour periods for minute bars. Omit start and end.",
        json_schema_extra={
            "description_zh": "新闻和日线按自然日。分钟线按滚动 24 小时。不能与 start 和 end 同传。"
        },
    )
    start: date | None = Field(
        default=None,
        description="First day, inclusive. Use the dataset timezone.",
        json_schema_extra={"description_zh": "包含开始日期。使用数据集时区。"},
    )
    end: date | None = Field(
        default=None,
        description="End day, exclusive. Use the dataset timezone.",
        json_schema_extra={"description_zh": "不含结束日期。使用数据集时区。"},
    )

    @field_validator("start", "end", mode="before")
    @classmethod
    def calendar_day(cls, value):
        # Pydantic also accepts Unix timestamps and datetimes at midnight by default.
        if value is None or type(value) is date:
            return value
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Expected a YYYY-MM-DD date")
        return value

    @model_validator(mode="after")
    def check_range(self):
        if self.start is None and self.end is None:
            return self
        if self.days is not None or self.start is None or self.end is None or self.start >= self.end:
            raise ValueError("Use days or a complete [start, end) range")
        return self
