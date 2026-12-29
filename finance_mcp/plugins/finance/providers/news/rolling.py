"""Read rolling feeds without initializing an application or storage."""

import lxml.etree as etree

from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES

from . import calendar, hkma, rss


def provider(source):
    if source not in SOURCES or SOURCES[source]["history"]:
        raise ValueError(f"Unsupported rolling source: {source}")
    if source == "hkma":
        return hkma
    return calendar if source.endswith("_calendar") else rss


async def download(source, *, reader=None):
    if reader is None:
        reader = provider(source)
    try:
        rows = await reader.download(source, SOURCES[source]["url"])
        if not rows:
            raise ValueError
        return list({row["news_id"]: row for row in rows}.values())
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        StopIteration,
        OverflowError,
        etree.LxmlError,
    ) as exc:
        raise ProviderError("invalid_news_feed") from exc
