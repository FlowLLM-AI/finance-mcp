"""Read or verify a local partition using only authorized reference tables."""

import json
from dataclasses import dataclass
from datetime import datetime

from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

from ..quality.funds import fund_close
from ..quality.minutes import SLOTS, minute_coverage
from ..quality.partition import PREMARKET_INPUTS, complete, inspect_partition
from ..quality.prices import PRICE_INPUTS
from ..quality.revisions import validate_values
from ..quality.tails import TAIL_DAY
from ..store import source
from .live import live_view
from .views import AUCTIONS, US_TABLES, classified, consensus, unambiguous


class InvalidColumns(ValueError):
    """The requested projection does not match the selected view."""


@dataclass(frozen=True)
class PartitionView:
    dataset: str
    day: str
    view: str
    reference_as_of: datetime | None

    @property
    def api(self):
        return source(self.dataset)

    @property
    def dated(self):
        return len(self.day) == 8 and self.day.isdigit()

    @property
    def reviewed_fund(self):
        return self.view == "quality" and self.api == "fund_daily" and self.day == TAIL_DAY

    def inspect(self, coverage):
        spec = API_REGISTRY.get(self.dataset)
        return (
            (coverage or self.view == "quality")
            and spec is not None
            and spec.review_for(self.day) in {"prices", "premarket"}
        )

    def references(self, coverage):
        """Validate the selection and declare required and optional sources before reading."""
        if self.reviewed_fund:
            return ("etf_mins", "etf_mins_1min"), ()
        if self.reference_as_of is not None and (
            self.view != "quality" or self.api not in {"stk_premarket", *PRICE_INPUTS}
        ):
            raise ValueError("Use reference_as_of with a supported quality view")
        if self.view == "quality" and not self.inspect(coverage):
            raise ValueError("No quality view for this partition")
        spec = API_REGISTRY.get(self.api)
        if self.view in {"quality", "unambiguous"}:
            if not spec or not spec.sort_fields or (self.view == "unambiguous" and spec.mode != "daily"):
                raise ValueError("Use a daily dataset with declared keys")
        elif self.view == "consensus":
            if self.dataset not in US_TABLES or not self.dated:
                raise ValueError("Use a US daily quote partition with declared keys")
        elif self.view == "classified":
            if self.api not in AUCTIONS or not self.dated:
                raise ValueError("Use stk_auction or etf_auction with a YYYYMMDD partition")
            return (*AUCTIONS, *AUCTIONS.values()), ()
        elif self.view in {"traded", "combined"}:
            slot = self.dataset.rsplit("_", 1)[-1]
            if self.api not in {"rt_min", "rt_etf_min"} or slot not in SLOTS or not self.dated:
                raise ValueError("Use a scheduled minute such as rt_min_0930 with a YYYYMMDD partition")
            return (self.api + "_daily",), ()

        if self.api in PRICE_INPUTS and self.inspect(coverage):
            return (), PRICE_INPUTS[self.api]
        if self.api == "stk_premarket" and self.inspect(coverage):
            return ("stock_basic",), PREMARKET_INPUTS
        if coverage and spec and spec.mode == "mins" and self.dated:
            required = ("daily",) if spec.market == "a_stock" else ("fund_daily", "etf_basic")
            return required, ()
        return (), ()

    def load(self, store, allowed, *, coverage=False):
        if self.reviewed_fund:
            return fund_close(store, self.reference_as_of)
        if self.view == "classified":
            return classified(store, self.api, self.day)
        if self.view in {"traded", "combined"}:
            slot = self.dataset.rsplit("_", 1)[-1]
            traded = self.view == "traded"
            selected = SLOTS[: SLOTS.index(slot) + 1] if traded else [slot]
            return live_view(store, self.api, self.day, selected, traded=traded)

        if self.view == "raw":
            info, rows = store.info(self.dataset, self.day), None
        else:
            project = consensus if self.view == "consensus" else unambiguous
            keys = list(API_REGISTRY[self.api].sort_fields)
            info, rows = project(store, self.dataset, self.day, keys)
        if not info or not self.inspect(coverage):
            return info, rows
        report, rows = inspect_partition(
            store, self.dataset, self.day, info, rows, allowed, self.reference_as_of
        )
        return dict(report, view=self.view), rows

    def coverage(self, store, allowed):
        info = None
        try:
            info, rows = self.load(store, allowed, coverage=True)
            if info and rows is None:
                spec = API_REGISTRY.get(self.api)
                # Hashed single-symbol queries do not represent the full market.
                if spec and spec.mode == "mins" and self.dated:
                    info = minute_coverage(store, spec.market, self.dataset, self.day, info)
                elif spec and spec.value_fields and self.dated:
                    import pandas as pd

                    with store.pinned_path(self.dataset, self.day, info["revision"]) as path:
                        validate_values(pd.read_parquet(path, columns=list(spec.value_fields)), spec)
                else:
                    store.resolve(self.dataset, self.day, info["revision"])
        except (ValueError, KeyError, FileNotFoundError):
            return {"complete": False, "partition": info}
        return {"complete": complete(info), "partition": info}

    def page(self, store, info, rows, *, offset, limit, columns):
        import polars as pl

        def select(query):
            query = query.slice(offset, limit)
            if columns:
                if len(set(columns)) != len(columns) or not set(columns).issubset(query.collect_schema()):
                    raise InvalidColumns("Expected unique column names from the requested view")
                query = query.select(columns)
            return json.loads(query.collect().write_json())

        if rows is not None:
            return select(rows.lazy())
        with store.pinned_path(self.dataset, self.day, info["revision"]) as path:
            return select(pl.scan_parquet(path))
