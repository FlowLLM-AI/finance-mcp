import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ..data import BaseDataConnector, Page, Resource, ResourceKey, content_revision
from ..providers import ProviderError

SHANGHAI = ZoneInfo("Asia/Shanghai")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class ClsNewsConnector(BaseDataConnector):
    def __init__(self, instance, client, limit=1500):
        self.instance, self.client, self.limit = instance, client, limit

    async def fetch(self, request):
        left, right = request.window

        def stamp(t):
            return t.astimezone(SHANGHAI).strftime("%Y-%m-%d %H:%M:%S")

        items = {}
        gaps = []
        pending = [(left, right)]
        count = 0
        while pending:
            start, end = pending.pop()
            count += 1
            if count > 256:
                raise ProviderError("request_limit")
            try:
                rows = await self.client.query(
                    "news", src="cls", start_date=stamp(start), end_date=stamp(end)
                )
            except ProviderError as exc:
                if exc.code != "truncated_page":
                    raise
                rows = None
            if rows is None or len(rows) >= self.limit:
                seconds = int((end - start).total_seconds())
                if seconds <= 1:
                    gaps.append((start, end))
                    continue
                mid = start + timedelta(seconds=seconds // 2)
                pending.extend([(mid, end), (start, mid)])
                continue
            for row in rows:
                at = datetime.fromisoformat(row["datetime"])
                if at.tzinfo is None:
                    at = at.replace(tzinfo=SHANGHAI)
                if not start <= at < end:
                    continue
                text = row["content"].strip()
                title = (row.get("title") or "").strip()
                if not text:
                    raise ProviderError("empty_news")
                native = row.get("id")
                source_id = (
                    str(native)
                    if native
                    else content_revision(canonical(["cls", at.isoformat(), title, text]))
                )
                body = {
                    "published_at": at.isoformat(),
                    "title": title,
                    "content": text,
                    "identity_kind": "native" if native else "synthetic",
                }
                key = ResourceKey(self.instance, source_id, content_revision(canonical(body)))
                items[key] = Resource(key=key, body=body, published_at=at)
        articles = sorted(items.values(), key=lambda r: (r.published_at, r.key.source_id))
        return Page(items=tuple(articles), complete_through=right, gaps=gaps)
