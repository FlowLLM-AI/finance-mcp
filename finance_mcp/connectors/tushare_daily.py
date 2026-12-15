from datetime import timedelta

from ..data import BaseDataConnector, Page, Resource, ResourceKey, content_revision
from .cls_news import SHANGHAI, canonical


class TushareDailyConnector(BaseDataConnector):
    def __init__(self, instance, client, dataset="daily"):
        self.instance, self.client, self.dataset = instance, client, dataset

    async def fetch(self, request):
        start, end = request.window
        date = start.astimezone(SHANGHAI)
        if date != date.replace(hour=0, minute=0, second=0, microsecond=0) or end - start != timedelta(
            days=1
        ):
            raise ValueError("expected local trading date")
        day = date.strftime("%Y%m%d")
        if self.dataset == "daily":
            calendar = await self.client.query("trade_cal", exchange="SSE", start_date=day, end_date=day)
            if (
                len(calendar) != 1
                or calendar[0]["cal_date"] != day
                or str(calendar[0]["is_open"]) not in {"0", "1"}
            ):
                return Page(gaps=[request.window])
            if not int(calendar[0]["is_open"]):
                return Page(complete_through=end)
        rows = await self.client.query(self.dataset, trade_date=day)
        limit = 2000 if self.dataset == "sge_daily" else 6000
        if not rows or len(rows) >= limit:
            return Page(gaps=[request.window])
        names = set()
        for row in rows:
            if (
                row["trade_date"] != day
                or not row["ts_code"]
                or row["ts_code"] in names
                or row.get("close") is None
            ):
                raise ValueError("invalid daily partition")
            names.add(row["ts_code"])
        rows.sort(key=lambda r: r["ts_code"])
        key = ResourceKey(self.instance, f"{self.dataset}/{day}", content_revision(canonical(rows)))
        return Page(items=(Resource(key=key, body=rows, published_at=date),), complete_through=end)
