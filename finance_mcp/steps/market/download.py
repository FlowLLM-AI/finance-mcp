"""Collect closed market observations and repair incomplete windows."""

import asyncio
from datetime import datetime, time
from typing import Literal

from flowllm import BaseStep, FlowError, Settings, register
from pydantic import Field

from ...components.market import binance, commodities
from ...components.market.coverage import check_minutes, reconcile
from ...components.market.store import Series, admit_gold
from ...utils.dates import DAY, SHANGHAI
from ...utils.files import atomic, checked, collecting, read
from ...utils.http import ProviderError
from ..shared import collection
from ..shared.date_range import DateRange
from .base import bounds, enabled, targets


class Batch(DateRange):
    datasets: list[str] = Field(min_length=1)
    symbols: list[str] | None = Field(None, min_length=1)


class WindowSettings(Settings):
    window: Literal["daily", "check"] | None = None


@register("market_download")
class MarketDownload(BaseStep):
    supports_targets = True
    input_model = Batch
    settings_model = WindowSettings

    async def download(self, series, start, end, implicit):
        if series.dataset == "wti_daily":
            rows = await commodities.wti()
            if implicit:
                # Observation dates can lag the wall clock by several days.
                start = min(start.date(), rows[-7:][0]["trade_date"])
                return [r for r in rows if start <= r["trade_date"] < end.date()]
            return [r for r in rows if start.date() <= r["trade_date"] < end.date()]
        if series.dataset == "metals_daily":

            async def admit():
                await asyncio.to_thread(admit_gold, series.root)

            return [await commodities.daily(series.symbol, start.date(), admit)]
        return await binance.history(series.symbol, start, end, daily=series.daily)

    async def windows(self, series, req, now):
        implicit = not req.start and not req.days
        pending = await asyncio.to_thread(series.windows) if implicit else []
        repair = self.settings.window == "check" or (
            self.settings.window == "daily" and series.dataset == "binance_daily" and now.hour != 0
        )
        if repair:
            budget = 2 * DAY
            for a, b in pending[:2]:
                stop = min(b, a + budget)
                yield a, stop
                budget -= stop - a
                if not budget:
                    break
            return
        latest = await asyncio.to_thread(series.latest) if implicit else None
        start, end = bounds(series, req, now, latest, download=True)
        if start >= end:
            return
        if series.minute:
            # Persist older chunks before advancing the high-water mark.
            if end - start > 7 * DAY:
                await asyncio.to_thread(series.mark, start, end - 7 * DAY, True)
            while start < end:
                left = max(start, end - 7 * DAY)
                yield left, end
                end = left
        elif series.dataset == "metals_daily":
            if implicit and latest:
                start = min(datetime.combine(latest, time.min, series.zone) + DAY, end - DAY)
            await asyncio.to_thread(series.mark, start, end, True)
            yield end - DAY, end
            if implicit:
                # Leave half of the hourly allowance for the other metal.
                remaining = 4
                for left, right in await asyncio.to_thread(series.windows):
                    while left < min(right, end - DAY) and remaining:
                        yield left, left + DAY
                        remaining -= 1
                        left += DAY
            else:
                while start < end - DAY:
                    yield start, start + DAY
                    start += DAY
        else:
            if series.dataset == "wti_daily" and pending:
                start = min(start, pending[0][0])
            yield start, end

    async def collect(self, series, req, now):
        scheduled = isinstance(self.settings, MarketDownloadSettings)
        base = {"dataset": series.dataset, "symbol": series.symbol}
        results = []
        async with collecting(series.state):
            checkpoint = checked(
                series.state, "check.json" if self.settings.window == "check" else "download.json"
            )
            slot = now.replace(second=0, microsecond=0).isoformat()
            # Before the 08:10 check, startup can only catch up the preceding run.
            check_day = now.date() - (2 if now.time() < time(8, 10) else 1) * DAY
            if scheduled:
                previous = await asyncio.to_thread(read, checkpoint, {}) or {}
                if previous.get("slot") == slot:
                    return []
                if self.settings.window == "check":
                    if (
                        previous.get("day") == check_day.isoformat()
                        and previous.get("daily_check") == "match"
                    ):
                        return []
                    await asyncio.to_thread(check_minutes, series, check_day)
            async for start, end in self.windows(series, req, now):
                result = {**base, "start": start.isoformat(), "end": end.isoformat()}
                try:
                    rows = await self.download(series, start, end, not req.days and not req.start)
                    if not rows:
                        result.update(status="no_observation", rows=0, empty_codes=[series.symbol])
                    else:
                        if series.dataset == "wti_daily" and rows[0]["trade_date"] < start.date():
                            start = datetime.combine(rows[0]["trade_date"], time.min, series.zone)
                            result["start"] = start.isoformat()
                        result.update(await asyncio.to_thread(series.publish, rows))
                        result["latest"] = rows[-1][series.key].isoformat()
                        await asyncio.to_thread(series.mark, start, end, False)
                except (ProviderError, FlowError, OSError, ValueError) as exc:
                    code = getattr(exc, "code", "storage_error")
                    result.update(error=code, retryable=getattr(exc, "retryable", False))
                    if code == "incomplete_klines":
                        result["empty_codes"] = [series.symbol]
                    await asyncio.to_thread(series.mark, start, end, True)
                results.append(result)
                if result.get("error") in ("gold_hourly_limit", "storage_error", "damaged_partition"):
                    break
            if series.dataset == "metals_daily" and results:
                results[-1]["pending"] = [
                    [a.isoformat(), b.isoformat()] for a, b in await asyncio.to_thread(series.windows)
                ]
            if not results:
                results.append({**base, "status": "not_closed" if req.start else "up_to_date", "rows": 0})
            if scheduled:
                state = {"slot": slot}
                if self.settings.window == "check":
                    status = await asyncio.to_thread(reconcile, series, check_day)
                    state.update(day=check_day.isoformat(), daily_check=status)
                    results[-1]["daily_check"] = status
                    if status == "mismatch":
                        start = datetime.combine(check_day, time.min, SHANGHAI)
                        daily = Series(series.root, "binance_daily", series.symbol)
                        async with collecting(daily.state):
                            await asyncio.to_thread(daily.mark, start, start + DAY, True)
                await asyncio.to_thread(atomic, checkpoint, state)
        return results

    async def execute(self, ctx):
        scheduled = isinstance(self.settings, MarketDownloadSettings)
        now = collection.clock(ctx)
        req = self.settings.batch if scheduled else ctx.request
        names = req.datasets
        if scheduled:
            names = [n for n in names if enabled(n)]
            if self.settings.window == "daily" and now.hour == 0:
                names = [n for n in names if n == "binance_daily"]
        results = []
        if names:
            for series in targets(ctx, names, req.symbols, mode="history"):
                try:
                    batch = await self.collect(series, req, now)
                except (FlowError, OSError, ValueError) as exc:
                    batch = [
                        {
                            "dataset": series.dataset,
                            "symbol": series.symbol,
                            "error": getattr(exc, "code", "storage_error"),
                            "retryable": False,
                        }
                    ]
                for item in batch:
                    await asyncio.to_thread(collection.observe, series.root, ctx.execution["job"], now, item)
                results.extend(batch)
        collection.finish(ctx, results)


class MarketDownloadSettings(WindowSettings):
    batch: Batch


@register("scheduled_market_download")
class ScheduledMarketDownload(MarketDownload):
    input_model = None
    settings_model = MarketDownloadSettings
