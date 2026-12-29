"""Decode provider responses and assemble one table from verified pages."""

import asyncio

from finance_mcp.core.http import ProviderError

from .pagination import NamechangePages, OffsetPages


def parse_page(result):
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
    return data


def _dataframe(rows, columns):
    import pandas as pd

    return pd.DataFrame(rows, columns=columns)


async def read_pages(endpoint, params, send, *, paginated):
    """Assemble the table in order after validating each page boundary."""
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
        data = await send(page, len(rows))
        items = data["items"]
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
