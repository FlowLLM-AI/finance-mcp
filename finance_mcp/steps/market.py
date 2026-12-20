"""FlowLLM entry points for free market data."""

import asyncio
import os
import re
from dataclasses import asdict
from datetime import UTC, datetime, time

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field, model_validator

from ..components.collection import SHANGHAI, checked, clock, collecting, finish, observe
from ..components.market import CATALOG, DAY, MINUTE, Series, admit_gold, as_day, serialize
from ..feeds import binance, commodities, market_realtime
from ..utils.date_range import DateRange
from ..utils.files import atomic, read
from ..utils.http import ProviderError


class Batch(DateRange):
    datasets: list[str] = Field(min_length=1)
    symbols: list[str] | None = Field(None, min_length=1)


class Live(Request):
    dataset: str
    symbols: list[str] | None = Field(None, min_length=1)


class Selection(DateRange):
    dataset: str
    symbol: str


class Query(Selection):
    columns: list[str] | None = Field(None, min_length=1)
    limit: int = Field(2000, ge=1, le=10000, strict=True)
    offset: int = Field(0, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_columns(self):
        fields = {
            "binance_1min": binance.COLUMNS,
            "binance_daily": binance.COLUMNS,
            "wti_daily": ("trade_date", "close"),
            "metals_spot": ("quoted_at", "price"),
            "metals_daily": ("trade_date", "open", "high", "low", "close"),
        }
        if self.columns and set(self.columns).difference(fields.get(self.dataset, ())):
            raise ValueError("Unknown column")
        return self


def enabled(name):
    if not name.startswith("metals_"):
        return True
    return os.getenv("FINANCE_METALS_ENABLED", "1") == "1" and (
        name == "metals_spot" or bool(os.getenv("GOLD_API_KEY"))
    )


def allowed(ctx, name, symbol):
    job = ctx.execution["job"]
    return ctx.caller.allows(job, target=name) or ctx.caller.allows(job, target=f"{name}:{symbol}")


def targets(ctx, names, symbols=None, *, mode=None):
    if not names or (symbols is not None and len(names) != 1):
        raise FlowError("invalid_request", "Specify symbols for exactly one dataset")
    result = []
    for name in dict.fromkeys(names):
        spec = CATALOG.get(name)
        if not spec or (mode == "live" and not spec.live) or (mode == "history" and spec.frequency == "spot"):
            raise FlowError("invalid_request", "Unknown dataset or unsupported operation")
        for symbol in dict.fromkeys(symbols or spec.symbols):
            if not re.fullmatch(binance.SYMBOL_PATTERN, symbol) or (
                not name.startswith("binance_") and symbol not in spec.symbols
            ):
                raise FlowError("invalid_request", "Invalid symbol")
            if not allowed(ctx, name, symbol):
                raise FlowError("not_found")
            if mode and not enabled(name):
                raise FlowError("dataset_disabled", name)
            result.append((name, symbol))
    return [Series(ctx.app.paths.resource / "market", name, symbol) for name, symbol in result]


@register("market_catalog")
class MarketCatalog(BaseStep):
    async def execute(self):
        ctx = self.context
        result = {}
        for name, spec in CATALOG.items():
            symbols = [s for s in spec.symbols if allowed(ctx, name, s)]
            if symbols:
                result[name] = {**asdict(spec), "symbols": symbols, "enabled": enabled(name)}
        ctx.response.answer = result


def bounds(series, req, now, latest, *, download):
    now = now.astimezone(series.zone)
    today = datetime.combine(now.date(), time.min, series.zone)
    stop = today if series.daily else now.replace(second=0, microsecond=0) if series.minute else now
    if req.start:
        start = datetime.combine(req.start, time.min, series.zone)
        end = datetime.combine(req.end, time.min, series.zone)
        return start, min(end, stop)
    if req.days:
        return stop - req.days * DAY, stop
    if not download:
        start = datetime.combine(as_day(latest), time.min, series.zone) if latest else today
        return start, min(start + DAY, stop)
    if series.minute:
        return (latest - 4 * MINUTE if latest else stop - DAY), stop
    start = today - 7 * DAY
    if latest:
        start = min(start, datetime.combine(as_day(latest), time.min, series.zone) - 6 * DAY)
    return start, stop


class LocalMarket(BaseStep):
    async def execute(self):
        ctx = self.context
        req = ctx.request
        (series,) = targets(ctx, [req.dataset], [req.symbol])
        latest = None if req.start or req.days else await asyncio.to_thread(series.latest)
        start, end = bounds(series, req, clock(ctx), latest, download=False)
        if isinstance(req, Query):
            answer = await asyncio.to_thread(series.query, start, end, req)
        else:
            answer = await asyncio.to_thread(series.coverage, start, end)
        ctx.response.answer = {"dataset": req.dataset, "symbol": req.symbol, **answer}
        if start >= end and req.start:
            ctx.response.answer["status"] = "not_closed"


@register("market_read")
class MarketRead(LocalMarket):
    input_model = Query


@register("market_coverage")
class MarketCoverage(LocalMarket):
    input_model = Selection


def reconcile(series, day):
    """Check the seven shared fields across two UTC minute partitions."""
    start = datetime.combine(day, time.min, SHANGHAI)
    end = start + DAY
    daily = Series(series.root, "binance_daily", series.symbol)
    bars = [r for _, rows, *_ in series.scan(start.astimezone(UTC), end.astimezone(UTC)) for r in rows]
    candles = [r for _, rows, *_ in daily.scan(start, end) for r in rows]
    if (
        not candles
        or len(bars) != 1440
        or any(r["open_time"] != start + i * MINUTE for i, r in enumerate(bars))
    ):
        return "unavailable"
    calculated = {
        "open": bars[0]["open"],
        "close": bars[-1]["close"],
        "high": max(r["high"] for r in bars),
        "low": min(r["low"] for r in bars),
        **{k: sum(r[k] for r in bars) for k in ("volume", "quote_volume", "trade_count")},
    }
    return "match" if all(candles[0][k] == v for k, v in calculated.items()) else "mismatch"


def check_minutes(series, check_day):
    start = datetime.combine(check_day, time.min, UTC)
    for day in series.coverage(start, start + DAY)["days"]:
        if day["status"] == "damaged":
            series.mark(start, start + DAY, True)
            continue
        for a, b in day["missing"]:
            series.mark(datetime.fromisoformat(a), datetime.fromisoformat(b), True)


@register("market_download")
class MarketDownload(BaseStep):
    input_model = Batch
    batch = None
    window = None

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
        base = {"dataset": series.dataset, "symbol": series.symbol}
        results = []
        async with collecting(series.state):
            checkpoint = checked(series.state, "check.json" if self.window == "check" else "download.json")
            slot = now.replace(second=0, microsecond=0).isoformat()
            # Before the 08:10 check, startup can only catch up the preceding run.
            check_day = now.date() - (2 if now.time() < time(8, 10) else 1) * DAY
            if self.batch:
                previous = await asyncio.to_thread(read, checkpoint, {}) or {}
                if previous.get("slot") == slot:
                    return []
                if self.window == "check":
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
            if self.batch:
                state = {"slot": slot}
                if self.window == "check":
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

    async def execute(self):
        ctx = self.context
        now = clock(ctx)
        req = Batch(**self.batch) if self.batch else ctx.request
        names = req.datasets
        if self.batch:
            names = [n for n in names if enabled(n)]
            if self.window == "daily" and now.hour == 0:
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
                    await asyncio.to_thread(observe, series.root, ctx.execution["job"], now, item)
                results.extend(batch)
        finish(ctx, results)


@register("market_realtime")
class MarketRealtime(BaseStep):
    input_model = Live
    batch = None

    async def download(self, series):
        if series.dataset == "binance_daily":
            return await market_realtime(dataset=series.dataset, symbol=series.symbol)
        return await commodities.spot(series.symbol)

    async def execute(self):
        ctx = self.context
        req = Live(**self.batch) if self.batch else ctx.request
        results = []
        if self.batch and not enabled(req.dataset):
            ctx.response.answer = []
            return
        for series in targets(ctx, [req.dataset], req.symbols, mode="live"):
            item: dict = {"dataset": series.dataset, "symbol": series.symbol}
            started = clock(ctx)
            try:
                async with collecting(series.state):
                    checkpoint = checked(series.state, "quote.json")
                    if self.batch:
                        cached = await asyncio.to_thread(read, checkpoint, {}) or {}
                        if cached.get("slot") == started.replace(second=0, microsecond=0).isoformat():
                            continue
                    quote = await self.download(series)
                    if series.spec.frequency == "spot":
                        item.update(await asyncio.to_thread(series.publish, [quote]))
                    item.update(serialize(quote), received_at=datetime.now(SHANGHAI).isoformat())
                    if self.batch:
                        await asyncio.to_thread(
                            atomic, checkpoint, {"slot": started.replace(second=0, microsecond=0).isoformat()}
                        )
            except (ProviderError, OSError, ValueError, FlowError) as exc:
                item.update(
                    error=getattr(exc, "code", "storage_error"), retryable=getattr(exc, "retryable", False)
                )
            await asyncio.to_thread(observe, series.root, ctx.execution["job"], started, item)
            results.append(item)
        finish(ctx, results)
