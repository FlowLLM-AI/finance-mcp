"""Dataset contracts and request variants for the supported Tushare APIs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Literal

import yaml

from .fields import (
    DAILY_FIELDS,
    ETF_BASIC_FIELDS,
    ETF_SHARE_SIZE_FIELDS,
    FINA_INDICATOR_FIELDS,
    FUND_ADJ_FIELDS,
    MINS_FIELDS,
    RT_K_FIELDS,
    STOCK_BASIC_FIELDS,
    US_DAILY_FIELDS,
    US_ETF_DAILY_FIELDS,
)

CATALOG = yaml.safe_load(Path(__file__).with_name("catalog.yaml").read_text())

MarketName = Literal["a_stock", "a_etf", "a_index", "us", "hk", "global"]


Review = Literal["prices", "premarket", "changes"]
ApiMode = Literal["static", "daily", "mins", "financial", "realtime"]


_LIST_STATUS_VARIANTS = tuple((("list_status", status),) for status in ("L", "D", "P"))
_TS_CODE_SORT_FIELDS = ("ts_code",)
_TRADE_DATE_SORT_FIELDS = ("ts_code", "trade_date")
_US_FACTOR_KEYS = ("ts_code", "trade_date", "exchange")
_OHLC = ("open", "high", "low", "close")
_MINUTE_SORT_FIELDS = ("ts_code", "trade_time", "freq")


@dataclass(frozen=True)
class ApiSpec:
    """Immutable request and storage rules for a dataset."""

    name: str
    market: MarketName
    mode: ApiMode
    date_param: str | None = None
    request_fields: tuple[str, ...] = ()
    endpoint: str | None = None
    index_param: str | None = None
    request_variants: tuple[tuple[tuple[str, str], ...], ...] = ((),)
    sort_fields: tuple[str, ...] = ()
    preserve_keys: tuple[str, ...] = ()
    value_fields: tuple[str, ...] = ()
    review: Review | None = None

    @property
    def backups(self) -> int:
        """Previous data versions, excluding independent repair evidence."""
        if self.mode == "realtime":
            return 0
        return 1 if self.mode in {"financial", "mins"} else 6

    def review_for(self, partition: str) -> Review | None:
        """Filtered queries have their own files and cannot represent an entire session."""
        if self.mode == "static":
            return self.review if partition == "static" else None
        return self.review if len(partition) == 8 and partition.isdigit() else None

    @property
    def paginated(self) -> bool:
        return CATALOG[self.name].get("pages", False)


def is_financial_history(spec: ApiSpec | None, params: dict) -> bool:
    """A ticker alone identifies a complete overseas financial history."""
    return spec is not None and spec.mode == "financial" and params.keys() == {"ts_code"}


def _daily(
    name: str,
    market: MarketName,
    fields: tuple[str, ...] = (),
    *,
    values: tuple[str, ...] = (),
    review: Review | None = None,
) -> ApiSpec:
    """One record per security and trading day."""
    return ApiSpec(
        name,
        market,
        "daily",
        date_param="trade_date",
        request_fields=fields,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS if values else (),
        value_fields=values,
        review=review,
    )


def _financial(name: str, market: MarketName, keys: tuple[str, ...]) -> ApiSpec:
    return ApiSpec(name, market, "financial", sort_fields=keys, preserve_keys=keys)


API_SPECS: tuple[ApiSpec, ...] = (
    ApiSpec("trade_cal", "a_stock", "static", sort_fields=("exchange", "cal_date")),
    ApiSpec(
        "stock_basic",
        "a_stock",
        "static",
        request_fields=STOCK_BASIC_FIELDS,
        request_variants=(*_LIST_STATUS_VARIANTS, (("list_status", "G"),), (("list_status", "UN"),)),
        sort_fields=_TS_CODE_SORT_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
    ),
    ApiSpec(
        "namechange",
        "a_stock",
        "static",
        sort_fields=("ts_code", "start_date", "ann_date", "end_date", "name", "change_reason"),
    ),
    ApiSpec(
        "etf_basic",
        "a_etf",
        "static",
        request_fields=ETF_BASIC_FIELDS,
        request_variants=_LIST_STATUS_VARIANTS,
        sort_fields=_TS_CODE_SORT_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
    ),
    ApiSpec("etf_index", "a_etf", "static", sort_fields=_TS_CODE_SORT_FIELDS),
    ApiSpec(
        "index_classify",
        "a_index",
        "static",
        request_variants=(
            (("src", "SW2014"),),
            (("src", "SW2021"),),
        ),
        request_fields=(
            "index_code",
            "industry_name",
            "parent_code",
            "level",
            "industry_code",
            "is_pub",
            "src",
        ),
        sort_fields=("src", "index_code"),
    ),
    ApiSpec(
        "index_member_all",
        "a_index",
        "static",
        request_variants=(
            (("is_new", "N"),),
            (("is_new", "Y"),),
        ),
        sort_fields=("l1_code", "l2_code", "l3_code", "ts_code", "in_date", "out_date", "is_new"),
    ),
    ApiSpec(
        "index_daily",
        "a_index",
        "static",
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "index_dailybasic",
        "a_index",
        "static",
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "index_global",
        "global",
        "static",
        review="prices",
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    _daily("daily", "a_stock", DAILY_FIELDS, values=_OHLC),
    _daily("adj_factor", "a_stock", values=("adj_factor",)),
    _daily("daily_basic", "a_stock"),
    _daily("bak_basic", "a_stock"),
    _daily("bak_daily", "a_stock"),
    _daily("stk_limit", "a_stock"),
    _daily("stk_factor", "a_stock"),
    _daily("margin_detail", "a_stock"),
    _daily("moneyflow", "a_stock"),
    ApiSpec(
        "fina_indicator_vip",
        "a_stock",
        "daily",
        date_param="ann_date",
        request_fields=FINA_INDICATOR_FIELDS,
        sort_fields=("ts_code", "ann_date", "end_date", "update_flag"),
    ),
    _daily("stk_premarket", "a_stock", review="premarket"),
    _daily("cyq_perf", "a_stock"),
    ApiSpec(
        "stk_auction",
        "a_stock",
        "daily",
        date_param="trade_date",
        request_variants=((("ts_type", "STK"),),),
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_auction",
        "a_etf",
        "daily",
        date_param="trade_date",
        endpoint="stk_auction",
        request_variants=((("ts_type", "ETF"),),),
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "suspend_d",
        "a_stock",
        "daily",
        date_param="trade_date",
        request_fields=("ts_code", "trade_date", "suspend_type", "suspend_timing"),
        # A security can suspend and resume on the same day. Keep every event.
        sort_fields=("ts_code", "trade_date", "suspend_type", "suspend_timing"),
    ),
    ApiSpec(
        "stock_st", "a_stock", "daily", date_param="trade_date", sort_fields=("ts_code", "trade_date", "type")
    ),
    ApiSpec(
        "index_weight",
        "a_index",
        "daily",
        date_param="trade_date",
        index_param="index_code",
        sort_fields=("index_code", "con_code", "trade_date"),
    ),
    _daily("sw_daily", "a_index"),
    _daily("fund_daily", "a_etf", values=_OHLC),
    _daily("fund_adj", "a_etf", FUND_ADJ_FIELDS, values=("adj_factor",)),
    _daily("etf_share_size", "a_etf", ETF_SHARE_SIZE_FIELDS),
    ApiSpec(
        "stk_mins", "a_stock", "mins", preserve_keys=_TS_CODE_SORT_FIELDS, sort_fields=_MINUTE_SORT_FIELDS
    ),
    ApiSpec(
        "stk_mins_1min",
        "a_stock",
        "mins",
        endpoint="stk_mins",
        request_fields=MINS_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_mins",
        "a_etf",
        "mins",
        request_fields=MINS_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_mins_1min",
        "a_etf",
        "mins",
        endpoint="etf_mins",
        request_fields=MINS_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec("us_tradecal", "us", "static", sort_fields=("cal_date",)),
    ApiSpec(
        "us_basic",
        "us",
        "static",
        sort_fields=("ts_code", "list_date", "delist_date", "name"),
        preserve_keys=("ts_code", "list_date"),
    ),
    ApiSpec(
        "us_etf_basic",
        "us",
        "static",
        sort_fields=("ts_code",),
        preserve_keys=_TS_CODE_SORT_FIELDS,
    ),
    _daily("us_etf_daily", "us", US_ETF_DAILY_FIELDS, review="prices"),
    _daily("us_daily", "us", US_DAILY_FIELDS, review="prices"),
    _daily("us_daily_adj", "us", review="prices"),
    ApiSpec(
        "us_adjfactor",
        "us",
        "daily",
        date_param="trade_date",
        sort_fields=_US_FACTOR_KEYS,
        preserve_keys=_US_FACTOR_KEYS,
        value_fields=("cum_adjfactor",),
        review="changes",
    ),
    _financial(
        "us_fina_indicator",
        "us",
        ("ts_code", "end_date", "report_type", "date_type", "notice_date"),
    ),
    ApiSpec("hk_tradecal", "hk", "static", sort_fields=("cal_date",)),
    ApiSpec(
        "hk_basic",
        "hk",
        "static",
        request_variants=_LIST_STATUS_VARIANTS,
        sort_fields=_TS_CODE_SORT_FIELDS,
        preserve_keys=_TS_CODE_SORT_FIELDS,
    ),
    _daily("hk_daily", "hk", review="prices"),
    _daily("hk_daily_adj", "hk", review="prices"),
    _daily("hk_adjfactor", "hk", values=("cum_adjfactor",)),
    _financial(
        "hk_fina_indicator",
        "hk",
        ("ts_code", "end_date", "report_type", "std_report_date"),
    ),
    ApiSpec(
        "rt_k",
        "a_stock",
        "realtime",
        request_fields=RT_K_FIELDS,
    ),
    ApiSpec("rt_min", "a_stock", "realtime"),
    ApiSpec("rt_min_daily", "a_stock", "realtime"),
    ApiSpec(
        "rt_etf_k",
        "a_etf",
        "realtime",
        request_fields=RT_K_FIELDS,
    ),
    ApiSpec("rt_etf_min", "a_etf", "realtime"),
    ApiSpec("rt_etf_min_daily", "a_etf", "realtime"),
)


API_REGISTRY = MappingProxyType({spec.name: spec for spec in API_SPECS})
