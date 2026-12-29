"""Tushare Pro client and shared market data for one application instance."""

import asyncio
import os
import time
from datetime import datetime
from hashlib import sha256

from reme_app import register

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, lock_directory, read
from finance_mcp.core.http import request
from finance_mcp.plugins.finance.data.tushare.collection.frames import concat_frames
from finance_mcp.plugins.finance.providers.tushare.pagination import PageBoundaryChanged
from finance_mcp.plugins.finance.providers.tushare.response import parse_page, read_pages
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY, CATALOG

from .base import BaseTushare

__all__ = ["TusharePro"]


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

        async def send(page, offset):
            attempts.clear()
            result = await request(
                "POST",
                url,
                before_attempt=admit,
                json={"api_name": endpoint, "token": token, "params": page, "fields": ",".join(fields)},
            )
            data = parse_page(result)
            if attempts:
                await asyncio.to_thread(
                    self.store.observe,
                    attempts[0],
                    {
                        "api": endpoint,
                        "page_offset": offset,
                        "attempts": attempts,
                        "rows": len(data["items"]),
                        "code": params.get("ts_code")
                        if endpoint == "index_global" or endpoint.endswith("_indicator")
                        else None,
                    },
                )
            return data

        return await read_pages(endpoint, params, send, paginated=paginated)
