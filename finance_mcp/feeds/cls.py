"""Fetch and normalize CLS telegraphs without application or workspace state."""

import asyncio
import hashlib
import re
from collections.abc import Mapping
from datetime import datetime, timedelta
from html import unescape
from operator import itemgetter
from zoneinfo import ZoneInfo

from ..utils.http import ProviderError, request
from .catalog import NEWS

SHANGHAI = ZoneInfo("Asia/Shanghai")
URL = NEWS["cls"]["url"]
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cls.cn/telegraph"}
BY_TIME = itemgetter("published_at", "news_id")


def _params(cursor):
    params: dict[str, str | int] = {
        "refresh_type": 1,
        "rn": 50,
        "last_time": cursor,
        "app": "CailianpressWeb",
        "os": "web",
        "sv": "8.7.9",
    }
    query = "&".join(f"{key}={params[key]}" for key in sorted(params, key=str.upper))
    digest = hashlib.sha1(query.encode(), usedforsecurity=False).hexdigest()
    params["sign"] = hashlib.md5(digest.encode(), usedforsecurity=False).hexdigest()
    return params


def _text(value):
    return " ".join(unescape(re.sub(r"</?[a-zA-Z][^>]*>", " ", value or "")).split())


def _positive_int(value):
    # int(True) and int(1.5) would silently collide with article ID 1.
    if isinstance(value, str) and value.isdecimal():
        value = int(value)
    if type(value) is not int or value <= 0:
        raise ProviderError("invalid_cls_news")
    return value


def _article(row, stamp):
    news_id = _positive_int(row["id"])
    published = datetime.fromtimestamp(stamp, SHANGHAI)
    modified = datetime.fromtimestamp(_positive_int(row.get("modified_time") or stamp), SHANGHAI)
    title = _text(row.get("title"))
    content = _text(row.get("content") or row.get("brief")) or title
    if not content:
        raise ProviderError("invalid_cls_news")
    return {
        "news_id": str(news_id),
        "published_at": published.isoformat(),
        "modified_at": modified.isoformat(),
        "title": title,
        "content": content,
        "url": f"https://www.cls.cn/detail/{news_id}",
    }


async def download(
    start: datetime | None = None,
    end: datetime | None = None,
    *,
    recent: Mapping[str, str] | None = None,
) -> list[dict]:
    """Fetch normalized news into memory. No application, files or credentials required."""
    end = end or datetime.now(SHANGHAI)
    recent = recent or {}
    if start is None and not recent:
        start = end - timedelta(hours=24)
    until = int(end.timestamp())
    since = int(start.timestamp()) if start else 0
    # Even if every saved ID was withdrawn, stop after passing the oldest anchor.
    cutoff = int(datetime.fromisoformat(min(recent.values())).timestamp()) if recent else since
    cursor = until
    items = {}
    while cursor > cutoff:
        payload = await request("GET", URL, headers=HEADERS, params=_params(cursor))
        if not isinstance(payload, dict) or payload.get("errno") != 0:
            raise ProviderError("cls_request_failed")
        data = payload.get("data")
        rows = data.get("roll_data") if isinstance(data, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ProviderError("incomplete_cls_page")

        oldest = cursor
        try:
            for row in rows:
                stamp = _positive_int(row["ctime"])
                oldest = min(oldest, stamp)
                if since <= stamp < until:
                    article = _article(row, stamp)
                    key = article["news_id"]
                    if key not in items or article["modified_at"] > items[key]["modified_at"]:
                        items[key] = article
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as error:
            raise ProviderError("invalid_cls_news") from error
        # Keep the entire overlapping page so edits and late arrivals survive.
        if not items.keys().isdisjoint(recent) or oldest <= cutoff:
            break
        if oldest >= cursor:
            raise ProviderError("stalled_cls_page")
        cursor = oldest
        await asyncio.sleep(1)
    return sorted(items.values(), key=BY_TIME)
