"""Calendar boundaries shared by the built-in data jobs."""

import re
from datetime import date

from flowllm import Request
from pydantic import Field, field_validator, model_validator


class DateRange(Request):
    days: int | None = Field(
        default=None,
        strict=True,
        gt=0,
        le=3660,
        description="Shanghai calendar days including today for news, 24-hour periods for candles.",
    )
    start: date | None = Field(
        default=None, description="First day, inclusive. Shanghai for news, UTC for candles."
    )
    end: date | None = Field(
        default=None, description="End day, exclusive. Shanghai for news, UTC for candles."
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
