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


ApiMode = Literal["static", "daily", "mins", "financial", "realtime"]


_LIST_STATUS_VARIANTS = tuple((("list_status", status),) for status in ("L", "D", "P"))
_TS_CODE_SORT_FIELDS = ("ts_code",)
_TRADE_DATE_SORT_FIELDS = ("ts_code", "trade_date")
_MINUTE_SORT_FIELDS = ("ts_code", "trade_time", "freq")


@dataclass(frozen=True)
class ApiSpec:
    """Immutable request and storage rules for a dataset."""

    name: str
    market: MarketName
    mode: ApiMode
    date_param: str | None = None
    request_fields: tuple[str, ...] = ()
    paginated: bool = False
    endpoint: str | None = None
    index_param: str | None = None
    request_variants: tuple[tuple[tuple[str, str], ...], ...] = ((),)
    sort_fields: tuple[str, ...] = ()


API_SPECS: tuple[ApiSpec, ...] = (
    ApiSpec("trade_cal", "a_stock", "static", sort_fields=("exchange", "cal_date")),
    ApiSpec(
        "stock_basic",
        "a_stock",
        "static",
        request_fields=STOCK_BASIC_FIELDS,
        request_variants=(*_LIST_STATUS_VARIANTS, (("list_status", "G"),), (("list_status", "UN"),)),
        sort_fields=_TS_CODE_SORT_FIELDS,
    ),
    ApiSpec(
        "namechange",
        "a_stock",
        "static",
        paginated=True,
        sort_fields=("ts_code", "start_date", "ann_date", "end_date", "name", "change_reason"),
    ),
    ApiSpec(
        "etf_basic",
        "a_etf",
        "static",
        request_fields=ETF_BASIC_FIELDS,
        request_variants=_LIST_STATUS_VARIANTS,
        sort_fields=_TS_CODE_SORT_FIELDS,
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
        paginated=True,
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
        paginated=True,
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "index_dailybasic",
        "a_index",
        "static",
        paginated=True,
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "index_global",
        "global",
        "static",
        paginated=True,
        index_param="ts_code",
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "daily",
        "a_stock",
        "daily",
        date_param="trade_date",
        request_fields=DAILY_FIELDS,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec("adj_factor", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("daily_basic", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("bak_basic", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("bak_daily", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("stk_limit", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("stk_factor", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec(
        "margin_detail", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS
    ),
    ApiSpec("moneyflow", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec(
        "fina_indicator_vip",
        "a_stock",
        "daily",
        date_param="ann_date",
        request_fields=tuple(FINA_INDICATOR_FIELDS),
        sort_fields=("ts_code", "ann_date", "end_date", "update_flag"),
    ),
    ApiSpec(
        "stk_premarket", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS
    ),
    ApiSpec("cyq_perf", "a_stock", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec(
        "stk_auction",
        "a_stock",
        "daily",
        date_param="trade_date",
        request_variants=((("ts_type", "STK"),),),
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_auction",
        "a_etf",
        "daily",
        date_param="trade_date",
        endpoint="stk_auction",
        request_variants=((("ts_type", "ETF"),),),
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "suspend_d",
        "a_stock",
        "daily",
        date_param="trade_date",
        paginated=True,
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
    ApiSpec("sw_daily", "a_index", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec("fund_daily", "a_etf", "daily", date_param="trade_date", sort_fields=_TRADE_DATE_SORT_FIELDS),
    ApiSpec(
        "fund_adj",
        "a_etf",
        "daily",
        date_param="trade_date",
        request_fields=FUND_ADJ_FIELDS,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_share_size",
        "a_etf",
        "daily",
        date_param="trade_date",
        request_fields=ETF_SHARE_SIZE_FIELDS,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec("stk_mins", "a_stock", "mins", sort_fields=_MINUTE_SORT_FIELDS),
    ApiSpec(
        "stk_mins_1min",
        "a_stock",
        "mins",
        endpoint="stk_mins",
        request_fields=MINS_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_mins",
        "a_etf",
        "mins",
        request_fields=MINS_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec(
        "etf_mins_1min",
        "a_etf",
        "mins",
        endpoint="etf_mins",
        request_fields=MINS_FIELDS,
        sort_fields=_MINUTE_SORT_FIELDS,
    ),
    ApiSpec("us_tradecal", "us", "static", paginated=True, sort_fields=("cal_date",)),
    ApiSpec(
        "us_basic",
        "us",
        "static",
        paginated=True,
        sort_fields=("ts_code", "list_date", "delist_date", "name"),
    ),
    ApiSpec(
        "us_etf_basic",
        "us",
        "static",
        paginated=True,
        sort_fields=("ts_code",),
    ),
    ApiSpec(
        "us_etf_daily",
        "us",
        "daily",
        date_param="trade_date",
        request_fields=US_ETF_DAILY_FIELDS,
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "us_daily",
        "us",
        "daily",
        date_param="trade_date",
        request_fields=US_DAILY_FIELDS,
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "us_daily_adj",
        "us",
        "daily",
        date_param="trade_date",
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "us_adjfactor",
        "us",
        "daily",
        date_param="trade_date",
        paginated=True,
        sort_fields=("ts_code", "trade_date", "exchange"),
    ),
    ApiSpec(
        "us_fina_indicator",
        "us",
        "financial",
        paginated=True,
        sort_fields=("ts_code", "end_date", "report_type", "date_type", "notice_date"),
    ),
    ApiSpec("hk_tradecal", "hk", "static", paginated=True, sort_fields=("cal_date",)),
    ApiSpec(
        "hk_basic",
        "hk",
        "static",
        paginated=True,
        request_variants=_LIST_STATUS_VARIANTS,
        sort_fields=_TS_CODE_SORT_FIELDS,
    ),
    ApiSpec(
        "hk_daily",
        "hk",
        "daily",
        date_param="trade_date",
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "hk_daily_adj",
        "hk",
        "daily",
        date_param="trade_date",
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "hk_adjfactor",
        "hk",
        "daily",
        date_param="trade_date",
        paginated=True,
        sort_fields=_TRADE_DATE_SORT_FIELDS,
    ),
    ApiSpec(
        "hk_fina_indicator",
        "hk",
        "financial",
        paginated=True,
        sort_fields=("ts_code", "end_date", "report_type", "std_report_date"),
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
