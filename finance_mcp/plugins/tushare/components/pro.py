"""Tushare Pro client and shared market data for one application instance."""

import asyncio
import os
import time
from datetime import datetime
from hashlib import sha256

from reme_app import register

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, lock_directory, read
from finance_mcp.core.http import ProviderError, request

from ..collection.frames import concat_frames
from ..pagination import NamechangePages, OffsetPages, PageBoundaryChanged
from ..resources.api import API_REGISTRY, CATALOG
from .base import BaseTushare

__all__ = ["TusharePro"]


def _dataframe(rows, columns):
    import pandas as pd

    return pd.DataFrame(rows, columns=columns)


@register("pro")
class TusharePro(BaseTushare):
    @property
    def configured(self) -> bool:
        return bool(os.getenv("TUSHARE_TOKEN"))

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
        if spec is None:
            return await self.query(name, params, paginated=CATALOG[name].get("pages", False), guard=guard)
        requests = [
            params | dict(variant)
            for variant in spec.request_variants
            if all(params.get(key, value) == value for key, value in variant)
        ]
        frames = []
        for args in requests or [params]:
            # A new index session can shift every offset. Discard this symbol's
            # partial response and re-enter normal admission for each new page.
            retries = 0
            while True:
                try:
                    frame = await self.query(
                        spec.endpoint,
                        args,
                        spec.request_fields,
                        paginated=spec.paginated,
                        guard=guard,
                    )
                    break
                except PageBoundaryChanged:
                    if name != "index_global" or retries >= 2:
                        raise
                    retries += 1
                    await asyncio.sleep(2**retries)
            if frame.empty:
                # Optional listing states can be empty. A full refresh still needs
                # active listings and both historical and current industry data.
                if not params and (
                    args.get("list_status") == "L" or name in {"index_classify", "index_member_all"}
                ):
                    raise ValueError(f"Missing required group for {name}: {args}")
                continue
            if not set(spec.request_fields).issubset(frame.columns):
                raise ValueError(f"Incomplete schema for {name}")
            frames.append(frame)
        return await asyncio.to_thread(concat_frames, frames)

    async def query(self, endpoint, params, fields=(), *, paginated=False, guard=None):
        token = os.environ.get("TUSHARE_TOKEN")
        if not token:
            raise ValueError("TUSHARE_TOKEN is required")
        url = os.getenv("TUSHARE_BASE_URL") or "https://api.tushare.pro"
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
            if not isinstance(result, dict) or "code" not in result:
                raise ValueError("Malformed Tushare response")
            if result["code"] != 0:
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
                        "code": params.get("ts_code")
                        if endpoint == "index_global" or endpoint.endswith("_indicator")
                        else None,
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
