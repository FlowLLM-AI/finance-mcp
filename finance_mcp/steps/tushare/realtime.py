"""Capture the latest closed minute first, then recover earlier gaps per security."""

import asyncio
from datetime import datetime

from flowllm import FlowError, register

from ...components.tushare.api import API_REGISTRY
from ...components.tushare.store import SHANGHAI
from ...utils.files import atomic, read
from ...utils.http import ProviderError
from .base import Batch, MarketStep, partition
from .minutes import slots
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


def valid(frame, now, codes, opening=False):
    import pandas as pd

    frame = frame.rename(columns={"time": "trade_time", "code": "ts_code"})
    ts = pd.to_datetime(frame.trade_time, errors="coerce")
    use = frame.ts_code.isin(codes) & ts.dt.date.eq(now.date()) & ts.le(now.replace(tzinfo=None))
    if opening:
        use &= ts.dt.strftime("%H%M").ge("0930") & frame.open.gt(0) & frame.pre_close.gt(0)
    else:
        use &= (
            ts.dt.strftime("%H%M").isin(SLOTS)
            & ts.dt.second.eq(0)
            & frame.close.gt(0)
            & frame.vol.ge(0)
            & frame.amount.ge(0)
        )
        if "freq" in frame:
            use &= frame.freq.str.lower().eq("1min")
        frame["freq"] = "1min"
    return (
        frame.assign(slot=ts.dt.strftime("%H%M")).loc[use].drop_duplicates(["ts_code", "slot"], keep="last")
    )


def symbols(codes, opening, etf):
    if opening:
        patterns = sorted({code[0] + "*" + code[-3:] for code in codes})
        return patterns if etf else [",".join(patterns)]
    return [",".join(codes[i : i + 300]) for i in range(0, len(codes), 300)]


@register("tushare_realtime")
class Realtime(MarketStep):
    input_model = Batch
    market = None

    async def download(self, name, args):
        return await self.tushare.query(name, args, API_REGISTRY[name].request_fields)

    async def direct(self, now):
        req = self.context.request
        self.validate(req, live=True)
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
        self.finish(results)

    async def poll(self, api, slot, codes, deadline, opening=False):
        import pandas as pd

        store = self.tushare.store
        name = f"{api}_{slot}"
        if store.info(name, self.day):
            return []
        pending = set(codes)
        frames = []
        published = 0
        results = []
        while pending and datetime.now(SHANGHAI) < deadline:
            for symbol in symbols(sorted(pending), opening, self.market == "a_etf"):
                args = {"ts_code": symbol}
                if not opening:
                    args["freq"] = "1MIN"
                try:
                    async with asyncio.timeout(max(0, (deadline - datetime.now(SHANGHAI)).total_seconds())):
                        raw = await self.download(api, args)
                except (TimeoutError, ProviderError) as error:
                    if isinstance(error, ProviderError) and not error.retryable:
                        raise
                    continue
                if raw.empty:
                    continue
                frame = valid(raw, datetime.now(SHANGHAI), pending, opening)
                if not opening:
                    frame = frame[frame.slot == slot]
                if not frame.empty:
                    frames.append(frame)
                    pending.difference_update(frame.ts_code)
            coverage = 1 - len(pending) / len(codes)
            if (
                coverage > published
                and coverage >= 0.8
                and (opening or not pending or datetime.now(SHANGHAI).second >= 45)
            ):
                info = await asyncio.to_thread(
                    store.publish,
                    name,
                    self.day,
                    pd.concat(frames, ignore_index=True),
                    coverage=coverage,
                    expected=len(codes),
                    missing=sorted(pending),
                )
                results.append(info)
                published = coverage
                if opening:
                    break
            if pending:
                await asyncio.sleep(min(1, max(0, (deadline - datetime.now(SHANGHAI)).total_seconds())))
        if frames and len(codes) - len(pending) > round(published * len(codes)):
            partial_path = store.state(name, self.day) / "received.parquet"
            atomic(partial_path, pd.concat(frames, ignore_index=True).to_parquet(index=False))
        if not results:
            results.append(
                {"dataset": name, "day": self.day, "status": "incomplete", "missing": sorted(pending)}
            )
        return results

    async def repair(self, prefix, slot, codes, deadline):
        import pandas as pd

        store = self.tushare.store
        path = store.state(prefix + "_min_daily", self.day) / "gaps.json"
        gaps = {k: set(v) for k, v in read(path, {}).items()}
        halted = suspended(store, self.day) if self.market == "a_stock" else set()
        observed = set()
        for prior in SLOTS:
            if prior >= slot:
                break
            if prior not in gaps:
                name = prefix + "_min_" + prior
                info = store.info(name, self.day)
                missing = set(info["missing"] if info else codes)
                raw = store.state(name, self.day) / "received.parquet"
                if raw.is_file() and not raw.is_symlink():
                    missing.difference_update(pd.read_parquet(raw, columns=["ts_code"]).ts_code)
                gaps[prior] = missing
            observed.update(halted - gaps[prior])
        pending = {}
        for prior, missing_codes in gaps.items():
            for code in missing_codes:
                if code not in halted or code in observed:
                    pending.setdefault(code, set()).add(prior)
        frames = []
        for code, missing in pending.items():
            remaining = (deadline - datetime.now(SHANGHAI)).total_seconds()
            if remaining <= 0:
                break
            try:
                async with asyncio.timeout(remaining):
                    raw = await self.download(prefix + "_min_daily", {"ts_code": code, "freq": "1MIN"})
            except TimeoutError:
                break
            except ProviderError as error:
                if not error.retryable:
                    raise
                continue
            if raw.empty:
                continue
            frame = valid(raw, datetime.now(SHANGHAI), [code])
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
            results.append(
                {
                    "dataset": prefix + "_min_daily",
                    "day": self.day,
                    "status": "reconciled",
                    "remaining": sum(map(len, gaps.values())),
                    "halted": sorted(halted - observed),
                }
            )
        await asyncio.to_thread(atomic, path, {k: sorted(v) for k, v in gaps.items()})
        return results

    async def execute(self):
        now = self.clock()
        if not self.market:
            await self.direct(now)
            return
        if self.skip_unconfigured_schedule():
            return
        etf = self.market == "a_etf"
        prefix = "rt_etf" if etf else "rt"
        for suffix in ("_k", "_min", "_min_daily"):
            self.check(prefix + suffix)
        self.day = now.strftime("%Y%m%d")
        slot = now.strftime("%H%M")
        store = self.tushare.store
        if (
            not "0900" <= slot <= "1505"
            or (slot < "0930" and slot != "0900")
            or not calendar(store)[self.day]
        ):
            return
        codes = universe(store, self.day, etf)
        if not codes:
            raise ValueError("Empty live universe")
        if slot == "0900":
            self.finish([{"market": self.market, "day": self.day, "expected": len(codes)}])
            return
        deadline = now.replace(second=57, microsecond=0)
        if slot == "1505":
            deadline = now.replace(hour=15, minute=10, second=0, microsecond=0)
        with store.claim(prefix + "_min_" + slot, self.day):
            tasks = []
            if slot in SLOTS:
                tasks.append(self.poll(prefix + "_min", slot, codes, deadline))
            if slot < "0940":
                tasks.append(self.poll(prefix + "_k", "0930", codes, deadline, opening=True))
            if slot <= "1500" or slot == "1505":
                tasks.append(self.repair(prefix, slot, codes, deadline))
            batches = await asyncio.gather(*tasks, return_exceptions=True)
        results = []
        for batch in batches:
            if isinstance(batch, BaseException):
                results.append({"dataset": prefix, "error": str(batch)})
            else:
                results.extend(batch)
        for result in results:
            store.observe(now.isoformat(), result)
        self.finish(results)
