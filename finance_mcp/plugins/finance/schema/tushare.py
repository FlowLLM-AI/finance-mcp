"""TushareSelection, pagination and collection inputs and settings for Tushare."""

from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, StringConstraints, field_validator
from reme_app import Request, Settings

from .common import FixedBatch


class TushareSelection(Request):
    dataset: str
    partition: str = "static"
    view: Literal["raw", "combined", "traded", "classified", "unambiguous", "consensus", "quality"] = "raw"
    reference_as_of: AwareDatetime | None = None


class TushareReadRequest(TushareSelection):
    allow_conflicts: bool = Field(False, strict=True)
    offset: int = Field(default=0, ge=0, strict=True)
    limit: int = Field(default=100, ge=1, le=2000, strict=True)
    columns: list[str] | None = None


class TushareBatch(Request):
    datasets: list[str] = Field(min_length=1)
    day: str | None = Field(default=None, pattern=r"^[0-9]{8}$")
    days: int = Field(default=1, ge=1, le=3660, strict=True)
    params: dict[str, str | int | float | bool | list[str] | list[int]] = Field(default_factory=dict)

    @field_validator("day")
    @classmethod
    def calendar_day(cls, value):
        if value is not None:
            date.fromisoformat(value)
        return value

    @field_validator("datasets")
    @classmethod
    def distinct_datasets(cls, names):
        return list(dict.fromkeys(names))


Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Codes = Annotated[list[Code], Field(min_length=1)]


class TushareSettings(Settings):
    index_codes: dict[Literal["a_index", "global"], Codes] = Field(default_factory=dict)


class TushareWindowSettings(Settings):
    window: (
        Literal[
            "reference",
            "open",
            "close",
            "hk_open",
            "hk_close",
            "hk_financial",
            "us_open",
            "us_close",
            "us_financial",
            "global",
        ]
        | None
    ) = None


class TushareDownloadSettings(TushareWindowSettings, FixedBatch[TushareBatch]):
    pass


class TushareLiveSettings(Settings):
    market: Literal["a_stock", "a_etf"]
