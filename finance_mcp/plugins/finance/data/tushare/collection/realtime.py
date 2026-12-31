"""Collect snapshots, poll current minutes and repair gaps using one fixed daily roster."""

import asyncio
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, commit, read
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

from .. import Market
from ..quality.listings import stock_listings
from ..quality.minutes import SLOTS, valid_prices
from ..store import partition
from .schedule import calendar

if TYPE_CHECKING:
    from finance_mcp.plugins.finance.components.tushare import BaseTushare


async def snapshot(client, store, datasets, day, params):
    results = []
    for name in datasets:
        try:
            key = partition(name, day, params)
            with store.claim(name, key):
                frame = await client.fetch(name, params)
                if frame.empty:
                    results.append({"dataset": name, "day": day, "status": "empty"})
                else:
                    results.append(await commit(store.publish, name, key, frame))
        except (ValueError, ProviderError, KeyError) as exc:
            results.append({"dataset": name, "error": str(exc)})
    return results


def universe(store, day, etf):
    name = "etf_basic" if etf else "stock_basic"
    snapshot = store.snapshot([name], allow_conflicts=not etf)
    rows = [
        row for row in snapshot.table(name).iter_rows(named=True) if row["ts_code"].endswith((".SH", ".SZ"))
    ]
    review = {"source": name, "revision": snapshot.partitions[name]["static"]}
    if not etf:
        rows, decisions = stock_listings(rows, day)
        review.update(decisions)
    codes = sorted(
        {
            row["ts_code"]
            for row in rows
            if row["list_status"] == "L" and row.get("list_date") and row["list_date"] <= day
        }
    )
    return codes, review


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


@dataclass(frozen=True)
class LiveSession:
    client: "BaseTushare"
    store: Market
    market: str
    day: str

    async def bars(self, api, symbols, deadline):
        remaining = (deadline - datetime.now(SHANGHAI)).total_seconds()
        if remaining <= 0:
            return None
        try:
            async with asyncio.timeout(remaining):
                args = {"ts_code": ",".join(symbols), "freq": "1MIN"}
                raw = await self.client.query(api, args, API_REGISTRY[api].request_fields)
        except TimeoutError:
            return None
        except ProviderError as error:
            if not error.retryable:
                raise
            return None
        if raw.empty:
            return None
        try:
            return valid(raw, datetime.now(SHANGHAI), symbols)
        except (KeyError, AttributeError, TypeError, ValueError) as exc:
            raise ValueError(f"Malformed minute data from {api}") from exc

    async def poll(self, api, slot, codes, deadline):
        import pandas as pd

        store = self.store
        name = f"{api}_{slot}"
        if store.info(name, self.day):
            return []
        pending = set(codes)
        frames, errors = [], []
        rejected = set()
        while pending - rejected and datetime.now(SHANGHAI) < deadline:
            batch = sorted(pending - rejected)
            for i in range(0, len(batch), 300):
                symbols = batch[i : i + 300]
                try:
                    frame = await self.bars(api, symbols, deadline)
                except ValueError as exc:
                    # A malformed batch stays missing for daily repair. Keep polling other batches.
                    rejected.update(symbols)
                    errors.append({"dataset": name, "day": self.day, "error": str(exc), "symbols": symbols})
                    continue
                if frame is None:
                    continue
                frame = frame[frame.slot == slot]
                if not frame.empty:
                    frames.append(frame)
                    pending.difference_update(frame.ts_code)
            if pending - rejected:
                await asyncio.sleep(min(1, max(0, (deadline - datetime.now(SHANGHAI)).total_seconds())))
        if not frames:
            return [
                {"dataset": name, "day": self.day, "status": "incomplete", "missing": sorted(pending)},
                *errors,
            ]
        info = await commit(
            store.publish,
            name,
            self.day,
            pd.concat(frames, ignore_index=True),
            coverage=1 - len(pending) / len(codes),
            expected=len(codes),
            missing=sorted(pending),
        )
        return [info, *errors]

    async def repair(self, prefix, slot, codes, deadline):
        import pandas as pd

        store = self.store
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
        # Resume after the last attempt, even when an empty reply left its gaps open.
        cursor = path.with_name("repair-cursor.json")
        ordered = sorted(pending)
        start = bisect_right(ordered, read(cursor, "")) if ordered else 0
        frames, results = [], []
        last = None
        for code in ordered[start:] + ordered[:start]:
            if datetime.now(SHANGHAI) >= deadline:
                break
            last = code
            missing = pending[code]
            try:
                frame = await self.bars(prefix + "_min_daily", [code], deadline)
            except (ProviderError, ValueError, KeyError) as exc:
                # Keep earlier replies and avoid repeatedly hitting a failing endpoint.
                results.append(
                    {"dataset": prefix + "_min_daily", "day": self.day, "ts_code": code, "error": str(exc)}
                )
                break
            if frame is None:
                continue
            frame = frame[frame.slot.isin(missing)]
            if not frame.empty:
                frames.append(frame)
                for prior in frame.slot:
                    gaps[prior].remove(code)
        if frames:
            name = f"{prefix}_min_daily_{slot}"
            # A retry can fill different gaps in the same repair window.
            info = store.info(name, self.day)
            if info:
                with store.pinned_path(name, self.day, info["revision"]) as previous:
                    frames.insert(0, pd.read_parquet(previous))
            merged = pd.concat(frames, ignore_index=True).drop_duplicates(["ts_code", "slot"])
            results.append(await commit(store.publish, name, self.day, merged))
        if slot == "1505":
            remaining = sum(map(len, gaps.values()))
            review = read(store.state(prefix + "_min", self.day) / "listing-review.json", {})
            conflicts = review.get("listing_conflicts", [])
            problems = []
            if remaining:
                problems.append(f"{remaining} minute records still missing")
            if conflicts:
                problems.append(f"{len(conflicts)} unresolved stock listings")
            results.append(
                {
                    "dataset": prefix + "_min_daily",
                    "day": self.day,
                    "status": "incomplete" if problems else "complete",
                    "remaining": remaining,
                    "missing": sorted(set().union(*gaps.values())),
                    "listing_conflicts": conflicts,
                    **({"error": ", ".join(problems)} if problems else {}),
                    "halted": sorted(suspended(store, self.day)) if self.market == "a_stock" else [],
                }
            )
        await commit(atomic, path, {k: sorted(v) for k, v in gaps.items()})
        if last is not None:
            await commit(atomic, cursor, last)
        return results

    async def collect(self, now):
        etf = self.market == "a_etf"
        prefix = "rt_etf" if etf else "rt"
        slot = now.strftime("%H%M")
        store = self.store
        if (
            not "0900" <= slot <= "1505"
            or (slot < "0930" and slot != "0900")
            or not (await asyncio.to_thread(calendar, store))[self.day]
        ):
            return []
        # Keep the same denominator through restarts and later listing refreshes.
        roster = store.state(prefix + "_min", self.day) / "universe.json"
        codes = await asyncio.to_thread(read, roster)
        review = {}
        if codes is None:
            codes, review = await asyncio.to_thread(universe, store, self.day, etf)
        if not codes:
            raise ValueError("Empty live universe")
        if slot == "0900":
            return [{"market": self.market, "day": self.day, "expected": len(codes), **review}]
        if review:
            await commit(atomic, roster.with_name("listing-review.json"), review)
            await commit(atomic, roster, codes)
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
            await commit(store.observe, now.isoformat(), result)
        return results
