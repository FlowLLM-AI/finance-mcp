"""Closed ranges, incremental downloads and repair windows for one market series."""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import TYPE_CHECKING

from finance_mcp.core.dates import DAY, MINUTE, SHANGHAI
from finance_mcp.core.files import collecting, commit
from finance_mcp.core.http import ProviderError

from .coverage import check_minutes, reconcile
from .store import Series, as_day

if TYPE_CHECKING:
    from finance_mcp.plugins.finance.components.market import BaseMarket


def bounds(series, now, latest, *, start, end, days, download):
    now = now.astimezone(series.zone)
    today = datetime.combine(now.date(), time.min, series.zone)
    stop = today if series.daily else now.replace(second=0, microsecond=0) if series.minute else now
    if start:
        start = datetime.combine(start, time.min, series.zone)
        end = datetime.combine(end, time.min, series.zone)
        return start, min(end, stop)
    if days:
        return stop - days * DAY, stop
    if not download:
        start = datetime.combine(as_day(latest), time.min, series.zone) if latest else today
        return start, min(start + DAY, stop)
    if series.minute:
        return (latest - 4 * MINUTE if latest else stop - DAY), stop
    start = today - 7 * DAY
    if latest:
        start = min(start, datetime.combine(as_day(latest), time.min, series.zone) - 6 * DAY)
    return start, stop


@dataclass(frozen=True)
class History:
    provider: "BaseMarket"
    start: date | None
    end: date | None
    days: int | None
    window: str | None

    async def windows(self, series, now):
        implicit = not self.start and not self.days
        pending = await asyncio.to_thread(series.windows) if implicit else []
        repair = self.window == "check" or (
            self.window == "daily" and series.dataset == "binance_daily" and now.hour != 0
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
        start, end = bounds(
            series, now, latest, start=self.start, end=self.end, days=self.days, download=True
        )
        if start >= end:
            return
        if series.minute:
            # Persist older chunks before advancing the high-water mark.
            if end - start > 7 * DAY:
                await commit(series.mark, start, end - 7 * DAY, True)
            while start < end:
                left = max(start, end - 7 * DAY)
                yield left, end
                end = left
        elif series.dataset == "metals_daily":
            if implicit and latest:
                start = min(datetime.combine(latest, time.min, series.zone) + DAY, end - DAY)
            await commit(series.mark, start, end, True)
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

    async def collect(self, series, now, *, scheduled):
        base = {"dataset": series.dataset, "symbol": series.symbol}
        results = []
        async with collecting(series.state):
            checkpoint = "check" if self.window == "check" else "download"
            slot = now.replace(second=0, microsecond=0).isoformat()
            # Before the 08:10 check, startup can only catch up the preceding run.
            check_day = now.date() - (2 if now.time() < time(8, 10) else 1) * DAY
            if scheduled:
                previous = await asyncio.to_thread(series.checkpoint, checkpoint)
                if previous.get("slot") == slot:
                    return []
                if self.window == "check":
                    if (
                        previous.get("day") == check_day.isoformat()
                        and previous.get("daily_check") == "match"
                    ):
                        return []
                    await commit(check_minutes, series, check_day)
            async for start, end in self.windows(series, now):
                result = {**base, "start": start.isoformat(), "end": end.isoformat()}
                try:
                    rows = await self.provider.history(
                        series, start, end, implicit=not self.days and not self.start
                    )
                    if not rows:
                        result.update(status="no_observation", rows=0, empty_codes=[series.symbol])
                    else:
                        if series.dataset == "wti_daily" and rows[0]["trade_date"] < start.date():
                            start = datetime.combine(rows[0]["trade_date"], time.min, series.zone)
                            result["start"] = start.isoformat()
                        result.update(await commit(series.publish, rows))
                        result["latest"] = rows[-1][series.key].isoformat()
                        await commit(series.mark, start, end, False)
                except (ProviderError, OSError, ValueError) as exc:
                    result.update(
                        error=getattr(exc, "code", "storage_error"),
                        retryable=getattr(exc, "retryable", False),
                    )
                    if result["error"] == "incomplete_klines":
                        result["empty_codes"] = [series.symbol]
                    await commit(series.mark, start, end, True)
                results.append(result)
                if result.get("error") in ("gold_hourly_limit", "storage_error", "damaged_partition"):
                    break
            if series.dataset == "metals_daily" and results:
                results[-1]["pending"] = [
                    [a.isoformat(), b.isoformat()] for a, b in await asyncio.to_thread(series.windows)
                ]
            if not results:
                results.append({**base, "status": "not_closed" if self.start else "up_to_date", "rows": 0})
            if scheduled:
                state = {"slot": slot}
                if self.window == "check":
                    status = await asyncio.to_thread(reconcile, series, check_day)
                    state.update(day=check_day.isoformat(), daily_check=status)
                    results[-1]["daily_check"] = status
                    if status == "mismatch":
                        start = datetime.combine(check_day, time.min, SHANGHAI)
                        daily = Series(series.root, "binance_daily", series.symbol)
                        async with collecting(daily.state):
                            await commit(daily.mark, start, start + DAY, True)
                await commit(series.record, checkpoint, state)
        return results
