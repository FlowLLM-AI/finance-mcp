"""Tushare Pro client and shared market data for one application instance."""

import asyncio
import os
import time
from datetime import datetime
from functools import cached_property
from hashlib import sha256
from importlib import import_module

from flowllm import BaseComponent, FlowError, register

from ...utils.files import atomic, lock_directory, read
from ...utils.http import ProviderError, request
from .api import API_REGISTRY, CATALOG
from .pagination import NamechangePages, OffsetPages
from .store import SHANGHAI, Market


def concat_frames(frames):
    import pandas as pd

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _dataframe(rows, columns):
    import pandas as pd

    return pd.DataFrame(rows, columns=columns)


@register("pro")
class Tushare(BaseComponent):
    component_type = "tushare"

    def __init__(self, **settings):
        super().__init__(**settings)
        self.index_codes: dict[str, tuple[str, ...]] = {}
        groups = settings.get("index_codes", {})
        if not isinstance(groups, dict) or groups.keys() - {"a_index", "global"}:
            raise ValueError("index_codes must map a_index or global to a list of codes")
        for market, codes in groups.items():
            if (
                not isinstance(codes, list)
                or not codes
                or any(not isinstance(code, str) or not code.strip() for code in codes)
            ):
                raise ValueError(f"index_codes.{market} must be a non-empty list of codes")
            self.index_codes[market] = tuple(dict.fromkeys(code.strip() for code in codes))

    @cached_property
    def store(self) -> Market:
        if self.app is None:
            raise FlowError("not_started")
        path = self.app.paths.resource / "tushare"
        if path.resolve() != path:
            raise FlowError("invalid_path")
        return Market(path)

    def _claim(self, account, endpoint, interval):
        """Reserve only the next request. Never queue history ahead of live data."""
        folder = self.store.checked(".quota", account)
        with lock_directory(folder):
            path = folder / "slots.json"
            slots = read(path, {})
            now = time.time()
            wait = max(slots.get("all", 0), slots.get(endpoint, 0)) - now
            if wait > 0:
                return min(wait, 3)
            slots["all"] = now + interval
            spacing = {"rt_k": 3, "rt_etf_k": 1.5, "rt_min_daily": 1 / 3, "rt_etf_min_daily": 1 / 3}
            if endpoint in spacing:
                slots[endpoint] = now + spacing[endpoint]
                if endpoint.endswith("_daily"):
                    slots["rt_min_daily"] = slots["rt_etf_min_daily"] = slots[endpoint]
            atomic(path, slots)
            return 0

    async def fetch(self, name, params, *, guard=None):
        """Translate one logical query into all required provider variants and pages."""
        spec = API_REGISTRY.get(name)
        variants = spec.request_variants if spec else ((),)
        requests = [params | dict(v) for v in variants if all(params.get(k, val) == val for k, val in v)]
        frames = []
        for args in requests or [params]:
            frame = await self.query(
                (spec.endpoint or name) if spec else name,
                args,
                spec.request_fields if spec else (),
                paginated=CATALOG[name].get("pages", False),
                **({"guard": guard} if guard else {}),
            )
            if frame.empty:
                # Optional listing states can be empty. A full refresh still needs
                # active listings and both historical and current industry data.
                if not params and (
                    args.get("list_status") == "L" or name in {"index_classify", "index_member_all"}
                ):
                    raise ValueError(f"Missing required group for {name}: {args}")
                continue
            if spec and set(spec.request_fields) - set(frame.columns):
                raise ValueError(f"Incomplete schema for {name}")
            frames.append(frame)
        return await asyncio.to_thread(concat_frames, frames)

    async def query(self, endpoint, params, fields=(), *, paginated=False, guard=None):
        if endpoint == "pro_bar":
            return await self._pro_bar(params, guard)
        token = os.environ.get("TUSHARE_TOKEN")
        if not token:
            raise ValueError("TUSHARE_TOKEN is required")
        url = os.getenv("TUSHARE_BASE_URL") or os.getenv("TUSHARE_URL") or "https://api.tushare.pro"
        interval = 60 / max(1, int(os.environ.get("TUSHARE_RPM", "300")))
        account = sha256(token.encode()).hexdigest()[:16]

        attempts = []

        async def admit():
            while True:
                if guard:
                    await guard(endpoint, params)
                wait = await asyncio.to_thread(self._claim, account, endpoint, interval)
                if not wait:
                    attempts.append(datetime.now(SHANGHAI).isoformat())
                    return
                await asyncio.sleep(wait)

        rows = []
        columns = None
        pages = None
        if paginated:
            if {"offset", "limit"}.intersection(params):
                raise ValueError("Automatic pagination controls offset and limit")
            pages = NamechangePages() if endpoint == "namechange" else OffsetPages()
        more = False
        minimum_rows = 0
        while True:
            page = dict(params, offset=len(rows), limit=pages.limit) if pages else params
            attempts.clear()
            result = await request(
                "POST",
                url,
                before_attempt=admit,
                json={"api_name": endpoint, "token": token, "params": page, "fields": ",".join(fields)},
            )
            if result.get("code") != 0:
                raise ProviderError(f"tushare_{result.get('code')}", retryable=False)
            data = result.get("data")
            if (
                not isinstance(data, dict)
                or not isinstance(data.get("items"), list)
                or not isinstance(data.get("fields"), list)
            ):
                raise ValueError("Malformed Tushare response")
            items = data["items"]
            if attempts:
                await asyncio.to_thread(
                    self.store.observe,
                    attempts[0],
                    {
                        "api": endpoint,
                        "page_offset": len(rows),
                        "attempts": attempts,
                        "rows": len(items),
                        "code": params.get("ts_code") if endpoint.endswith("_indicator") else None,
                    },
                )
            if not items:
                if more or data.get("has_more"):
                    raise ValueError("Empty intermediate page")
                break
            if columns is not None and columns != data["fields"]:
                raise ValueError("Changed Tushare page schema")
            columns = data["fields"]
            if (
                not columns
                or not all(isinstance(column, str) and column for column in columns)
                or len(set(columns)) != len(columns)
                or any(not isinstance(row, list) or len(row) != len(columns) for row in items)
            ):
                raise ValueError("Malformed Tushare page")
            more = bool(data.get("has_more"))
            if pages:
                if len(items) > pages.limit:
                    raise ValueError("Malformed Tushare page")
                if more:
                    minimum_rows = max(minimum_rows, len(rows) + len(items) + 1)
                more = more or len(items) == pages.limit
                items = await asyncio.to_thread(pages.accept, items, columns, more)
            elif more:
                raise ValueError("Incomplete response, narrow the request")
            rows.extend(items)
            if not more:
                if len(rows) < minimum_rows:
                    raise ValueError("Final page ended before the advertised next row")
                break
        return await asyncio.to_thread(_dataframe, rows, columns)

    async def _pro_bar(self, params, guard):
        """The SDK computes adjusted prices locally. Route its raw reads through our quota."""
        try:
            tushare = import_module("tushare")
        except ImportError as exc:
            raise ValueError("Install finance-mcp[bar] for pro_bar") from exc
        loop = asyncio.get_running_loop()
        query = self.query

        class Adapter:
            def __getattr__(self, name):
                def fetch(**kwargs):
                    args = {k: v for k, v in kwargs.items() if v is not None}
                    return asyncio.run_coroutine_threadsafe(query(name, args, guard=guard), loop).result()

                return fetch

        result = await asyncio.to_thread(tushare.pro_bar, api=Adapter(), retry_count=1, **params)
        if result is None:
            raise ValueError("No pro_bar result")
        return result
