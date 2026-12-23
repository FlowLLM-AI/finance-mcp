"""Capture the latest closed minute first, then recover earlier gaps per security."""

import asyncio
from datetime import datetime
from typing import Literal

from flowllm import FlowError, Settings, register

from ...components.tushare.api import API_REGISTRY
from ...components.tushare.store import SHANGHAI
from ...utils.files import atomic, read
from ...utils.http import ProviderError
from ..shared import collection
from .base import Batch, MarketStep, partition
from .minutes import slots, valid_prices
from .schedule import calendar

SLOTS = slots(1)


def universe(store, day, etf):
    name = "etf_basic" if etf else "stock_basic"
    frame = store.snapshot([name]).table(name)
    return sorted(
        {
            row["ts_code"]
            for row in frame.iter_rows(named=True)
            if row["ts_code"].endswith((".SH", ".SZ"))
            and row["list_status"] == "L"
            and row.get("list_date")
            and row["list_date"] <= day
        }
    )


def suspended(store, day):
    if not store.info("suspend_d", day):
        return set()
    events = store.snapshot(["suspend_d"], day, day).table("suspend_d", day)
    full, other = set(), set()
    for code, kind, timing in events.select("ts_code", "suspend_type", "suspend_timing").iter_rows():
        (full if kind == "S" and not timing else other).add(code)
    return full - other


def valid(frame, now, codes):
    import pandas as pd

    frame = frame.rename(columns={"time": "trade_time", "code": "ts_code"})
    ts = pd.to_datetime(frame.trade_time, errors="coerce")
    slot = ts.dt.strftime("%H%M")
    use = (
        frame.ts_code.isin(codes)
        & ts.dt.date.eq(now.date())
        & ts.le(now.replace(tzinfo=None))
        & ts.eq(ts.dt.floor("min"))
        & slot.isin(SLOTS)
        & frame.close.gt(0)
        & valid_prices(frame, slot.eq("0930"))
    )
    if "freq" in frame:
        use &= frame.freq.str.lower().eq("1min")
    frame = frame.assign(freq="1min", slot=slot)
    return frame.loc[use & ~frame.duplicated(["ts_code", "slot"], keep=False)]


@register("tushare_realtime")
class Realtime(MarketStep):
    input_model = Batch

    async def execute(self, ctx):
        now = collection.clock(ctx)
        req = ctx.request
        self.validate(ctx, req, live=True)
        day = now.strftime("%Y%m%d")
        if req.days != 1 or req.day not in (None, day):
            raise FlowError("invalid_request", "Live requests must use today")
        results = []
        for name in req.datasets:
            try:
                frame = await self.tushare.fetch(name, req.params)
                if frame.empty:
                    results.append({"dataset": name, "day": day, "status": "empty"})
                else:
                    results.append(
                        await asyncio.to_thread(
                            self.tushare.store.publish, name, partition(name, day, req.params), frame
                        )
                    )
            except (ValueError, ProviderError, KeyError) as exc:
                results.append({"dataset": name, "error": str(exc)})
        self.finish(ctx, results)


class LiveSettings(Settings):
    market: Literal["a_stock", "a_etf"]


@register("scheduled_tushare_realtime")
class ScheduledRealtime(MarketStep):
    settings_model = LiveSettings

    async def download(self, name, args):
        return await self.tushare.query(name, args, API_REGISTRY[name].request_fields)

    async def bars(self, api, symbols, deadline):
        remaining = (deadline - datetime.now(SHANGHAI)).total_seconds()
        if remaining <= 0:
            return None
        try:
            async with asyncio.timeout(remaining):
                raw = await self.download(api, {"ts_code": ",".join(symbols), "freq": "1MIN"})
        except TimeoutError:
            return None
        except ProviderError as error:
            if not error.retryable:
                raise
            return None
        return None if raw.empty else valid(raw, datetime.now(SHANGHAI), symbols)

    async def poll(self, api, slot, codes, deadline):
        import pandas as pd

        store = self.tushare.store
        name = f"{api}_{slot}"
        if store.info(name, self.day):
            return []
        pending = set(codes)
        frames = []
        while pending and datetime.now(SHANGHAI) < deadline:
            batch = sorted(pending)
            for i in range(0, len(batch), 300):
                frame = await self.bars(api, batch[i : i + 300], deadline)
                if frame is None:
                    continue
                frame = frame[frame.slot == slot]
                if not frame.empty:
                    frames.append(frame)
                    pending.difference_update(frame.ts_code)
            if pending:
                await asyncio.sleep(min(1, max(0, (deadline - datetime.now(SHANGHAI)).total_seconds())))
        if not frames:
            return [{"dataset": name, "day": self.day, "status": "incomplete", "missing": sorted(pending)}]
        info = await asyncio.to_thread(
            store.publish,
            name,
            self.day,
            pd.concat(frames, ignore_index=True),
            coverage=1 - len(pending) / len(codes),
            expected=len(codes),
            missing=sorted(pending),
        )
        return [info]

    async def repair(self, prefix, slot, codes, deadline):
        import pandas as pd

        store = self.tushare.store
        path = store.state(prefix + "_min_daily", self.day) / "gaps.json"
        gaps = {k: set(v) for k, v in read(path, {}).items()}
        pending = {}
        for prior in SLOTS:
            if prior >= slot:
                break
            if prior not in gaps:
                info = store.info(prefix + "_min_" + prior, self.day)
                gaps[prior] = set(info["missing"] if info else codes)
            for code in gaps[prior]:
                pending.setdefault(code, set()).add(prior)
        frames = []
        for code, missing in pending.items():
            if datetime.now(SHANGHAI) >= deadline:
                break
            frame = await self.bars(prefix + "_min_daily", [code], deadline)
            if frame is None:
                continue
            frame = frame[frame.slot.isin(missing)]
            if not frame.empty:
                frames.append(frame)
                for prior in frame.slot:
                    gaps[prior].remove(code)
        results = []
        if frames:
            name = f"{prefix}_min_daily_{slot}"
            # A retry can fill different gaps in the same repair window.
            info = store.info(name, self.day)
            if info:
                with store.pinned_path(name, self.day, info["revision"]) as previous:
                    frames.insert(0, pd.read_parquet(previous))
            merged = pd.concat(frames, ignore_index=True).drop_duplicates(["ts_code", "slot"])
            results.append(await asyncio.to_thread(store.publish, name, self.day, merged))
        if slot == "1505":
            remaining = sum(map(len, gaps.values()))
            results.append(
                {
                    "dataset": prefix + "_min_daily",
                    "day": self.day,
                    "status": "incomplete" if remaining else "complete",
                    "remaining": remaining,
                    "missing": sorted(set().union(*gaps.values())),
                    **({"error": f"{remaining} minute records still missing"} if remaining else {}),
                    "halted": sorted(suspended(store, self.day)) if self.settings.market == "a_stock" else [],
                }
            )
        await asyncio.to_thread(atomic, path, {k: sorted(v) for k, v in gaps.items()})
        return results

    async def execute(self, ctx):
        now = collection.clock(ctx)
        if self.skip_unconfigured_schedule(ctx):
            return
        etf = self.settings.market == "a_etf"
        prefix = "rt_etf" if etf else "rt"
        for suffix in ("_min", "_min_daily"):
            self.check(ctx, prefix + suffix)
        self.day = now.strftime("%Y%m%d")
        slot = now.strftime("%H%M")
        store = self.tushare.store
        if (
            not "0900" <= slot <= "1505"
            or (slot < "0930" and slot != "0900")
            or not calendar(store)[self.day]
        ):
            return
        # Keep the same denominator through restarts and later listing refreshes.
        roster = store.state(prefix + "_min", self.day) / "universe.json"
        codes = read(roster) or universe(store, self.day, etf)
        if not codes:
            raise ValueError("Empty live universe")
        if slot == "0900":
            self.finish(ctx, [{"market": self.settings.market, "day": self.day, "expected": len(codes)}])
            return
        if not roster.exists():
            atomic(roster, codes)
        deadline = now.replace(second=57, microsecond=0)
        if slot == "1505":
            deadline = now.replace(hour=15, minute=10, second=0, microsecond=0)
        with store.claim(prefix + "_min_" + slot, self.day):
            tasks = []
            if slot in SLOTS:
                tasks.append(self.poll(prefix + "_min", slot, codes, deadline))
            tasks.append(self.repair(prefix, slot, codes, deadline))
            batches = await asyncio.gather(*tasks, return_exceptions=True)
        results = []
        for batch in batches:
            if isinstance(batch, BaseException):
                results.append({"dataset": prefix, "error": str(batch)})
            else:
                results.extend(batch)
        for result in results:
            await asyncio.to_thread(store.observe, now.isoformat(), result)
        self.finish(ctx, results)
