"""Dataset, symbol, range and column selections and settings for market jobs."""

from typing import Literal

from pydantic import Field, model_validator
from reme_app import Request, Settings

from ..resources.market.catalog import COLUMNS
from .common import DateRange, FixedBatch


class MarketSelection(DateRange):
    dataset: str = Field(
        description="Dataset from market_catalog.",
        json_schema_extra={"description_zh": "market_catalog 返回的数据集。"},
    )
    symbol: str = Field(
        description="Symbol for the selected dataset.",
        json_schema_extra={"description_zh": "所选数据集的标的代码。"},
    )


class MarketReadRequest(MarketSelection):
    columns: list[str] | None = Field(None, min_length=1)
    limit: int = Field(2000, ge=1, le=10000, strict=True)
    offset: int = Field(0, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_columns(self):
        if self.columns and set(self.columns).difference(COLUMNS.get(self.dataset, ())):
            raise ValueError("Unknown column")
        return self


class MarketDownloadRequest(DateRange):
    datasets: list[str] = Field(min_length=1)
    symbols: list[str] | None = Field(None, min_length=1)


class MarketRealtimeRequest(Request):
    dataset: str
    symbols: list[str] | None = Field(None, min_length=1)


class MarketWindowSettings(Settings):
    window: Literal["daily", "check"] | None = None


class MarketDownloadSettings(MarketWindowSettings, FixedBatch[MarketDownloadRequest]):
    pass
