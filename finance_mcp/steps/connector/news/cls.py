"""CLS telegraphs. One JSONL file per Shanghai day, one line per news ID."""

import asyncio
import hashlib
import json
import random
import re
from collections import defaultdict
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from html import unescape
from itertools import islice
from operator import itemgetter
from pathlib import Path
from zoneinfo import ZoneInfo

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field, model_validator

from ....utils.files import atomic, lock_directory, read
from ....utils.http import ProviderError, request

SHANGHAI = ZoneInfo("Asia/Shanghai")
URL = "https://www.cls.cn/v1/roll/get_roll_list"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cls.cn/telegraph"}
BY_TIME = itemgetter("published_at", "news_id")


class NewsRange(Request):
    days: int | None = Field(
        default=None, gt=0, le=3660, description="Shanghai calendar days including today."
    )
    start: date | None = Field(default=None, description="First day, inclusive.")
    end: date | None = Field(default=None, description="Last boundary, exclusive.")

    @model_validator(mode="after")
    def check_range(self):
        if self.start is None and self.end is None:
            return self
        if self.days is not None or self.start is None or self.end is None or self.start >= self.end:
            raise ValueError("Use days or a complete [start, end) range")
        return self

    def bounds(self):
        now = datetime.now(SHANGHAI)
        if self.start and self.end:
            return datetime.combine(self.start, time.min, SHANGHAI), datetime.combine(
                self.end, time.min, SHANGHAI
            )
        if self.days:
            first = now.date() - timedelta(days=self.days - 1)
            return datetime.combine(first, time.min, SHANGHAI), now
        return None, now


class NewsRead(NewsRange):
    consumer: str | None = Field(
        None, min_length=1, max_length=128, description="Advance this consumer on read."
    )
    limit: int = Field(50, gt=0)


def _directory(ctx) -> Path:
    if not ctx.caller.allows(ctx.execution["job"], target="cls_news"):
        raise FlowError("not_found")
    root = ctx.app.paths.workspace / "resource" / "cls_news"
    if root.resolve() != root:
        raise FlowError("invalid_path")
    return root


def _files(root, *, newest_first):
    return sorted(root.glob("[0-9]" * 8 + ".jsonl"), reverse=newest_first)


def _lines(path, offset=0):
    if path.is_symlink():
        raise FlowError("invalid_path")
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            for line in islice(stream, offset, None):
                yield json.loads(line)


def _recent(root) -> dict[str, str]:
    recent = {}
    for path in _files(root, newest_first=True):
        for article in sorted(_lines(path), key=BY_TIME, reverse=True):
            recent[article["news_id"]] = article["published_at"]
            if len(recent) == 10:
                return recent
    return recent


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


def _article(row):
    news_id = int(row["id"])
    published = datetime.fromtimestamp(int(row["ctime"]), SHANGHAI)
    modified = datetime.fromtimestamp(int(row.get("modified_time") or row["ctime"]), SHANGHAI)
    title = _text(row.get("title"))
    content = _text(row.get("content") or row.get("brief")) or title
    if not content or news_id <= 0:
        raise ProviderError("invalid_cls_news")
    return {
        "news_id": str(news_id),
        "published_at": published.isoformat(),
        "modified_at": modified.isoformat(),
        "title": title,
        "content": content,
        "url": f"https://www.cls.cn/detail/{news_id}",
    }


@register("cls_news_download_step")
class ClsNewsDownloadStep(BaseStep):
    input_model = NewsRange
    random_delay_seconds = 0

    @staticmethod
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
                    stamp = int(row["ctime"])
                    oldest = min(oldest, stamp)
                    if since <= stamp < until:
                        article = _article(row)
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

    @staticmethod
    def _save(root, articles):
        days = defaultdict(list)
        for article in articles:
            day = article["published_at"][:10].replace("-", "")
            days[day].append(article)

        inserted = updated = 0
        with lock_directory(root):
            for day, batch in sorted(days.items()):
                path = root / f"{day}.jsonl"
                # Replacing an existing dict value preserves its line number.
                records = {row["news_id"]: row for row in _lines(path)}
                changed = False
                for article in batch:
                    key = article["news_id"]
                    old = records.get(key)
                    if old is None:
                        inserted += 1
                    elif old == article or old["modified_at"] > article["modified_at"]:
                        continue
                    else:
                        updated += 1
                    records[key] = article
                    changed = True
                if changed:
                    data = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records.values())
                    atomic(path, data.encode())
        return {"inserted": inserted, "updated": updated, "unchanged": len(articles) - inserted - updated}

    async def execute(self):
        ctx = self.context
        root = _directory(ctx)
        if self.random_delay_seconds:
            await asyncio.sleep(random.uniform(0, self.random_delay_seconds))
        args = ctx.request if isinstance(ctx.request, NewsRange) else NewsRange()
        start, end = args.bounds()
        recent = await asyncio.to_thread(_recent, root) if start is None else None
        try:
            articles = await self.download(start, end, recent=recent)
        except ProviderError as error:
            raise FlowError(error.code, retryable=True) from error
        ctx.response.answer = await asyncio.to_thread(self._save, root, articles)


@register("cls_news_read_step")
class ClsNewsReadStep(BaseStep):
    input_model = NewsRead

    @staticmethod
    def _read(root, args: NewsRead):
        if not root.exists():
            return {"items": []}
        start, end = args.bounds()
        first = start.strftime("%Y%m%d") if start else ""
        stop = end.strftime("%Y%m%d") if args.end else None
        items = []
        with lock_directory(root):
            path = root / "cursors.json"
            cursors = read(path, {}) if args.consumer else {}
            offsets = cursors.setdefault(args.consumer, {}) if args.consumer else {}
            for file in _files(root, newest_first=not args.consumer):
                day = file.stem
                if day < first or (stop and day >= stop):
                    continue
                offset = offsets.get(day, 0)
                rows = _lines(file, offset)
                if not args.consumer:
                    rows = sorted(rows, key=BY_TIME, reverse=True)
                batch = list(islice(rows, args.limit - len(items)))
                items.extend(batch)
                if batch and args.consumer:
                    offsets[day] = offset + len(batch)
                if len(items) == args.limit:
                    break
            if items and args.consumer:
                atomic(path, cursors)
        return {"items": items}

    async def execute(self):
        ctx = self.context
        ctx.response.answer = await asyncio.to_thread(self._read, _directory(ctx), ctx.request)
