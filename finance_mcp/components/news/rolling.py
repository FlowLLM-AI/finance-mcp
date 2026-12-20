"""Download the current publication window for a news source or calendar."""

from datetime import date

import lxml.etree as etree
from lxml import html

from ...utils.http import ProviderError, request
from .calendar import fomc_calendar, nbs_calendar
from .catalog import SOURCES
from .rss import article, rss


async def download(source):
    if source not in SOURCES or SOURCES[source]["history"]:
        raise ValueError(f"Unsupported rolling source: {source}")
    url = SOURCES[source]["url"]
    try:
        if source == "hkma":
            data = await request("GET", url)
            if not data["header"]["success"]:
                raise ValueError
            rows = [
                article(r["link"], r["title"], r["link"], date.fromisoformat(r["date"]))
                for r in data["result"]["records"]
            ]
        else:
            raw = await request("GET", url, raw=True, follow_redirects=True)
            if source.endswith("_calendar"):
                page = html.fromstring(raw.decode("utf-8-sig"))
                rows = list(nbs_calendar(page) if source == "nbs_calendar" else fomc_calendar(page))
            else:
                rows = list(rss(raw))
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
