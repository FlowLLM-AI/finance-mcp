"""Normalize RSS items and dated news articles."""

import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import lxml.etree as etree

from finance_mcp.core import http
from finance_mcp.core.dates import SHANGHAI


def article(key, title, url, published, summary=""):
    link = urlsplit(url)
    if link.scheme not in ("https", "http") or not link.hostname or not title.strip():
        raise ValueError
    return {
        "news_id": key or url,
        "title": title.strip(),
        "url": url,
        "content": summary.strip(),
        "published_at": published.isoformat(),
        "time_precision": "second" if isinstance(published, datetime) else "day",
    }


def rss(content):
    root = etree.fromstring(content, etree.XMLParser(resolve_entities=False, no_network=True))
    for item in root.findall("./channel/item"):
        stamp = item.findtext("pubDate", "").strip()
        if re.match(r"^\d{4}-", stamp):
            published = datetime.fromisoformat(stamp)
            if published.tzinfo is None:
                published = published.replace(tzinfo=SHANGHAI)
        else:
            published = parsedate_to_datetime(stamp)
        if published.utcoffset() is None:
            raise ValueError
        yield article(
            item.findtext("guid") or item.findtext("docId"),
            item.findtext("title", ""),
            item.findtext("link", "").strip(),
            published.astimezone(SHANGHAI),
            item.findtext("description", ""),
        )


async def download(source, url):
    content = await http.request("GET", url, raw=True, follow_redirects=True)
    return list(rss(content))
