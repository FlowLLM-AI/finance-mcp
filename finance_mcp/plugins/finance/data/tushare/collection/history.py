"""One historical collection run. Only the client and archive are shared between calls."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING

from finance_mcp.core.files import atomic, commit, read
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY, CATALOG, is_financial_history

from .. import Market
from ..quality.minutes import grid
from ..store import partition, source
from . import batches, publication, schedule, unpublished
from .frames import concat_frames
from .roster import overdue, queue_fund_gaps
from .schedule import calendar

if TYPE_CHECKING:
    from finance_mcp.plugins.finance.components.tushare import BaseTushare


@dataclass(frozen=True)
class History:
    client: "BaseTushare"
    store: Market
    now: datetime
    window: str | None
    scheduled: bool

    @property
    def admit(self):
        return partial(schedule.guard, self.store) if self.scheduled else None

    async def collect(self, datasets, *, day, days, params):
        plan = schedule.plan(
            self.store, datasets, self.now, window=self.window, day=day, count=days, params=params
        )
        results = []
        sessions = set()
        while True:
            try:
                item = await asyncio.to_thread(next, plan, None)
            except (KeyError, ValueError, FileNotFoundError) as error:
                # A later calendar or roster may be unavailable after earlier publications succeeded.
                results.append({"datasets": datasets, "stage": "planning", "error": str(error)})
                break
            if item is None:
                break
            sessions.add(item[1])
            results.extend(await self.collect_day(*item))
        if sessions and self.window == "close" and all(API_REGISTRY[n].mode == "mins" for n in datasets):
            results.extend(await self.backfill(datasets, min(sessions)))
        return results

    async def backfill(self, datasets, before):
        """Older dates must not block or change the result of the rolling close window."""
        results = []
        funds = {"etf_mins_1min", "etf_mins"}.issubset(datasets)
        started = self.now.isoformat()

        async def failed(stage, error):
            result = {
                "backfill": stage,
                "dataset": "stock_basic" if stage == "stock_sample" else "etf_basic",
                "day": "static",
                "error": str(error),
            }
            await commit(self.store.observe, started, result)
            results.append(result)

        if funds:
            try:
                await commit(queue_fund_gaps, self.store, self.now.strftime("%Y%m%d"))
            except (OSError, ValueError, KeyError) as exc:
                await failed("minute_roster", exc)
        for name, session in await asyncio.to_thread(overdue, self.store, datasets, before):
            results.extend(await self.collect_day(name, session, {}, pending_only=True))
        if funds:
            try:
                targets = await commit(unpublished.reserve, self.store, self.now, before)
            except (OSError, ValueError, KeyError) as exc:
                await failed("inventory", exc)
            else:
                for target, day in targets:
                    result = await self.collect_unpublished(target, day)
                    if result:
                        results.append(result)
        if {"stk_mins", "stk_mins_1min"}.issubset(datasets):
            try:
                targets = await commit(unpublished.reserve, self.store, self.now, before, stock=True)
                for target, day in targets:
                    with self.store.claim(source(target), day):
                        if not await asyncio.to_thread(unpublished.vacant, self.store, target, day):
                            continue
                        sample = await unpublished.probe_stock(
                            self.client, self.store, target, day, partial(unpublished.admit, self.admit)
                        )
                        result = {"backfill": "stock_sample", "day": day, "dataset": target, **sample}
                        await commit(self.store.observe, started, result)
                        results.append(result)
            except (ProviderError, OSError, ValueError, KeyError) as exc:
                await failed("stock_sample", exc)
        return results

    async def collect_unpublished(self, target, day):
        name = source(target)
        freq = target.rsplit("_", 1)[1]
        try:
            with self.store.claim(name, day):
                if not await asyncio.to_thread(unpublished.vacant, self.store, target, day):
                    return None
                result = await self.collect_partition(name, day, {}, freq, create_only=True)
        except (ProviderError, ValueError, KeyError, OSError) as error:
            result = {"dataset": target, "day": day, "error": str(error)}
        result["backfill"] = "unpublished"
        await commit(self.store.observe, self.now.isoformat(), result)
        return result

    async def collect_day(self, name, day, params, *, pending_only=False):
        store = self.store
        started = self.now.isoformat()
        spec = API_REGISTRY.get(name)
        frequencies = [None]
        pending = None
        if spec and spec.mode == "mins" and not params:
            frequencies = ["1min"] if name.endswith("_1min") else ["5min", "15min"]
            if self.window:
                pending = store.checked(".pending", day, name)

        def failure(error, freq=None):
            result = {"dataset": name, "day": day, "params": params, "error": str(error)}
            if pending_only:
                result["backfill"] = "retry"
            if freq and not name.endswith("_1min"):
                result["dataset"] = f"{name}_{freq}"
            if is_financial_history(spec, params):
                result["ts_code"] = params["ts_code"]
            elif name == "us_basic" and params:
                result["day"] = partition(name, day, params)
            return result

        results = []
        # The claim covers all frequencies sharing the same pending marker.
        try:
            with store.claim(name, partition(name, day, params)):
                missing_only = False
                marker = {}
                if pending:
                    marker = await asyncio.to_thread(read, pending)
                    if pending_only and marker is None:
                        return []
                    marker = marker or {}
                    if pending_only and marker.get("retry_after", "") > self.now.strftime("%Y%m%d"):
                        return []
                    if "missing_only" in marker:
                        targets = marker["missing_only"]
                        if not targets or not set(targets).issubset(frequencies):
                            raise ValueError(f"Invalid pending frequencies for {name}/{day}")
                        frequencies = [freq for freq in frequencies if freq in targets]
                        missing_only = True
                    await commit(atomic, pending, marker | {"started": started})
                for freq in frequencies:
                    try:
                        result = await self.collect_partition(
                            name, day, params, freq, missing_only=missing_only
                        )
                    except (ProviderError, ValueError, KeyError, FileNotFoundError) as error:
                        result = failure(error, freq)
                    if pending_only:
                        result["backfill"] = "retry"
                    results.append(result)
                    await commit(store.observe, started, result)
                if pending:
                    remaining = [
                        freq
                        for freq, item in zip(frequencies, results, strict=True)
                        if "error" in item or item.get("missing")
                    ]
                    if not remaining:
                        await commit(store.clear_pending, pending)
                    elif missing_only:
                        retry = {"started": started, "missing_only": remaining}
                        if pending_only and all("error" in item for item in results):
                            # Cap retries for the same unproductive repair. A roster
                            # expansion, a partial success or a new failure resets the delay.
                            errors = [item["error"] for item in results]
                            attempts = 1 + (
                                marker.get("attempts", 0) if marker.get("errors") == errors else 0
                            )
                            delay = (1, 2, 4, 7)[min(attempts, 4) - 1]
                            retry.update(
                                attempts=attempts,
                                errors=errors,
                                retry_after=(self.now + timedelta(days=delay)).strftime("%Y%m%d"),
                            )
                        await commit(atomic, pending, retry)
        except (ValueError, FileNotFoundError) as error:
            result = failure(error)
            await commit(store.observe, started, result)
            results.append(result)
        return results

    async def download(self, name, day, params):
        spec = API_REGISTRY.get(name)
        args = dict(params)
        date = CATALOG[name].get("date")
        if date:
            if str(args.get(date, day)) != day:
                raise ValueError(f"{date} must match day")
            args[date] = day
        if is_financial_history(spec, params):
            args.update(start_date="20100101", end_date=day)
        if spec and spec.mode == "mins":
            if not args.get("ts_code"):
                raise ValueError("A custom minute query requires ts_code")
            points = grid(day, args.setdefault("freq", "1min" if name.endswith("_1min") else "15min"))
            args.setdefault("start_date", min(points))
            args.setdefault("end_date", max(points))
        requests = [args]
        if spec and spec.index_param and spec.index_param not in args:
            codes = self.client.index_codes[spec.market]
            requests = [args | {spec.index_param: code} for code in codes]
        frames = []
        empty = []
        for query in requests:
            data = await self.client.fetch(name, query, guard=self.admit)
            if data.empty:
                if spec and spec.index_param:
                    empty.append(query[spec.index_param])
                continue
            await asyncio.to_thread(publication.check_response, data, spec, query, date, day)
            frames.append(data)
        return await asyncio.to_thread(concat_frames, frames), empty

    async def collect_partition(self, name, day, params, freq=None, *, missing_only=False, create_only=False):
        store = self.store
        spec = API_REGISTRY.get(name)
        target = f"{name}_{freq}" if freq and not name.endswith("_1min") else name
        part = partition(name, day, params)
        result = {"dataset": target, "day": part}
        if (
            spec
            and spec.market.startswith("a_")
            and (freq or CATALOG[name].get("date") == "trade_date")
            and await asyncio.to_thread(store.info, "trade_cal")
            and not (await asyncio.to_thread(calendar, store))[day]
        ):
            return dict(result, status="closed")
        details = {}
        # A single financial ticker owns an entire history partition. Other
        # parameterized requests write to independent query partitions.
        financial_history = is_financial_history(spec, params)
        previous = None
        if financial_history:
            previous = await asyncio.to_thread(store.info, name, part) or {}
            if previous.get("cutoff", "") > day:
                raise ValueError("Cannot replace a newer financial history with an earlier cutoff")
            details["cutoff"] = day
        checkpoint = None
        references = {}
        if freq:
            frame, checkpoint, references = await batches.download(
                self.client,
                store,
                spec,
                day,
                freq,
                target,
                details,
                guard=partial(unpublished.admit, self.admit) if create_only else self.admit,
                missing_only=missing_only,
                create_only=create_only,
            )
            if frame is None:
                return dict(result, status="unchanged")
        else:
            frame, empty = await self.download(name, day, params)
            if empty:
                result["empty_codes"] = empty
                if (
                    spec
                    and spec.index_param
                    and await asyncio.to_thread(
                        publication.previously_published, store, name, part, spec.index_param, empty
                    )
                ):
                    return dict(result, error="Missing previously published codes")
            if frame.empty:
                if previous:
                    raise ValueError(f"Empty previously published dataset {name}")
                if not params and self.window:
                    wait = await asyncio.to_thread(
                        publication.publication_check, store, name, day, frame, self.window, self.now
                    )
                    if wait:
                        return result | wait
                if not params and name in {
                    "stock_basic",
                    "us_basic",
                    "trade_cal",
                    "namechange",
                    "daily",
                    "adj_factor",
                    "daily_basic",
                    "stk_limit",
                    "bak_basic",
                }:
                    raise ValueError(f"Empty required dataset {name}")
                return dict(result, status="empty")
        frame = await asyncio.to_thread(publication.validate, frame, spec, details=details)

        return await commit(
            publication.publish,
            store,
            name,
            day,
            result,
            frame,
            full=not params or financial_history,
            window=self.window,
            now=self.now,
            details=details,
            checkpoint=checkpoint,
            create_only=create_only,
            references=references,
        )
