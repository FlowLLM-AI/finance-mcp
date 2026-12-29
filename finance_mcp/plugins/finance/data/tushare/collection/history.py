"""One historical collection run. Only the client and archive are shared between calls."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING

from finance_mcp.core.files import atomic, commit, read
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY, CATALOG, is_financial_history

from .. import Market
from ..quality.minutes import grid
from ..store import partition
from . import batches, publication, schedule
from .frames import concat_frames
from .roster import queue_fund_gaps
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
        planned = set()
        while True:
            try:
                item = await asyncio.to_thread(next, plan, None)
            except (KeyError, ValueError, FileNotFoundError) as error:
                # A later calendar or roster may be unavailable after earlier publications succeeded.
                results.append({"datasets": datasets, "stage": "planning", "error": str(error)})
                break
            if item is None:
                break
            planned.add(item[0])
            results.extend(await self.collect_day(*item))
        # Scan after the normal close jobs so a slow archive cannot delay today's bars.
        if self.window == "close" and {"etf_mins_1min", "etf_mins"} <= planned:
            try:
                queued = await commit(queue_fund_gaps, self.store, self.now.strftime("%Y%m%d"))
            except (OSError, ValueError, KeyError) as exc:
                results.append({"dataset": "etf_basic", "stage": "minute_roster", "error": str(exc)})
            else:
                for name, session in queued:
                    results.extend(await self.collect_day(name, session, {}, pending_only=True))
        return results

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

        def failure(error):
            result = {"dataset": name, "day": day, "params": params, "error": str(error)}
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
                if pending:
                    marker = await asyncio.to_thread(read, pending)
                    if pending_only and marker is None:
                        return []
                    marker = marker or {}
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
                        result = failure(error)
                    results.append(result)
                    await commit(store.observe, started, result)
                if pending and not any("error" in item for item in results):
                    await commit(store.clear_pending, pending)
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

    async def collect_partition(self, name, day, params, freq=None, *, missing_only=False):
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
                guard=self.admit,
                missing_only=missing_only,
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
            references=references,
        )
