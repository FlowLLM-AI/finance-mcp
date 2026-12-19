"""Tushare Pro. Use one rate budget across scheduled and manual calls."""

import asyncio
import os
import time
from importlib import import_module

from ..utils.http import ProviderError, request

_next = 0.0


async def query(endpoint, params, fields=(), *, paginated=False):
    if endpoint == "pro_bar":
        return await pro_bar(params)
    global _next
    token = os.environ.get("TUSHARE_TOKEN")
    if not token:
        raise ValueError("TUSHARE_TOKEN is required")
    url = os.environ.get("TUSHARE_URL", "https://api.tushare.pro")
    interval = 60 / max(1, int(os.environ.get("TUSHARE_RPM", "180")))
    rows = []
    columns = None
    previous = None
    while True:
        now = time.monotonic()
        delay = max(_next - now, 0)
        _next = now + delay + interval
        await asyncio.sleep(delay)
        page = dict(params, offset=len(rows), limit=1000) if paginated else params
        result = await request(
            "POST",
            url,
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
        if not items:
            if data.get("has_more"):
                raise ValueError("Empty intermediate page")
            break
        if items == previous or (columns is not None and columns != data["fields"]):
            raise ValueError("Repeated page or changed schema")
        previous = items
        columns = data["fields"]
        rows.extend(items)
        if not paginated or (len(items) < 1000 and not data.get("has_more")):
            if not paginated and data.get("has_more"):
                raise ValueError("Incomplete response, narrow the request")
            break
    import pandas as pd

    return pd.DataFrame(rows, columns=columns)


async def pro_bar(params):
    """The SDK computes adjusted prices locally. Route its raw reads through our quota."""
    try:
        tushare = import_module("tushare")
    except ImportError as exc:
        raise ValueError("Install finance-mcp[bar] for pro_bar") from exc
    loop = asyncio.get_running_loop()

    class Adapter:
        def __getattr__(self, name):
            def fetch(**kwargs):
                args = {k: v for k, v in kwargs.items() if v is not None}
                return asyncio.run_coroutine_threadsafe(query(name, args), loop).result()

            return fetch

    result = await asyncio.to_thread(tushare.pro_bar, api=Adapter(), retry_count=1, **params)
    if result is None:
        raise ValueError("No pro_bar result")
    return result
