"""Offline batches. Planning and publication stay outside the provider component."""

import asyncio
from datetime import datetime, timedelta
from functools import partial
from hashlib import sha256
from typing import Literal

from flowllm import Settings, register

from ...components.tushare.api import API_REGISTRY, CATALOG
from ...components.tushare.component import concat_frames
from ...utils.files import atomic
from ...utils.http import ProviderError
from ..shared import collection
from .base import Batch, MarketStep, partition
from .minutes import check_tail_revisions, complete_rows, grid, minute_requirements, read_batch, save_batch
from .schedule import calendar, guard, month_end, publication_retry, scheduled_days


def _redundant_rows(repeated, keys):
    """Drop a sparse row only when one actual row contains every known value."""
    import pandas as pd

    for _, group in repeated.groupby(keys, dropna=False, observed=True, sort=False):
        known = {
            row[0]: {(i, v) for i, v in enumerate(row[1:]) if not pd.isna(v)}
            for row in group.itertuples(index=True, name=None)
        }
        for index, values in known.items():
            if any(values < other for other in known.values()):
                yield index


def validate(frame, spec, *, details=None):
    """Resolve unambiguous offline duplicates and flag all remaining key conflicts."""
    keys = list(spec.sort_fields) if spec else []
    if not keys:
        # General calls have no declared business key.
        unique = frame.drop_duplicates()
        if details is not None and len(unique) != len(frame):
            details["duplicates_removed"] = len(frame) - len(unique)
        return unique.reset_index(drop=True)

    frame = frame.sort_values(keys, kind="stable").reset_index(drop=True)
    if not frame.duplicated(keys).any():
        return frame
    if spec.mode in {"mins", "realtime"}:
        raise ValueError(f"Duplicate records in {spec.name}")

    count = len(frame)
    frame = frame.drop_duplicates()
    repeated = frame.loc[frame.duplicated(keys, keep=False)]
    if not repeated.empty:
        frame = frame.drop(index=list(_redundant_rows(repeated, keys)))
    if details is not None:
        details["duplicates_removed"] = count - len(frame)

    conflicts = frame.loc[frame.duplicated(keys, keep=False), keys].drop_duplicates()
    if not conflicts.empty:
        if details is None:
            raise ValueError(f"Unreported conflicts in {spec.name}")
        codes = sorted(set(conflicts["ts_code"].dropna().astype(str))) if "ts_code" in keys else []
        details.update(status="conflicted", conflict_keys=len(conflicts), conflict_codes=codes[:20])
        # Upstream tie order may change between polls. Avoid spurious revisions.
        frame = frame.sort_values(keys + [col for col in frame if col not in keys], kind="stable")
    return frame.reset_index(drop=True)


def _check_response(data, spec, query, date, day):
    if spec and spec.index_param and not data[spec.index_param].eq(query[spec.index_param]).to_numpy().all():
        raise ValueError("Unexpected index code")
    if (
        spec
        and spec.mode == "financial"
        and "ts_code" in query
        and not data.ts_code.eq(query["ts_code"]).all()
    ):
        raise ValueError("Unexpected financial code")
    if spec and spec.mode == "mins":
        data["freq"] = query["freq"]
    if date in data and not data[date].astype(str).eq(day).to_numpy().all():
        raise ValueError("Provider returned a different date")


def _previously_published(store, name, part, column, empty):
    import pandas as pd

    if not store.info(name, part):
        return False
    old = pd.read_parquet(store.file(name, part), columns=[column])
    return bool(set(empty).intersection(old[column]))


class WindowSettings(Settings):
    window: (
        Literal[
            "reference",
            "open",
            "close",
            "hk_open",
            "hk_close",
            "hk_financial",
            "us_open",
            "us_close",
            "us_financial",
            "global",
        ]
        | None
    ) = None


@register("tushare_download")
class Download(MarketStep):
    input_model = Batch
    settings_model = WindowSettings

    def plan(self, req, now):
        store = self.tushare.store
        window = self.settings.window
        end = datetime.strptime(req.day, "%Y%m%d") if req.day else now
        if window == "open":
            for day in scheduled_days(store, "open", now, req.days):
                for name in req.datasets:
                    if name not in {"margin_detail", "etf_share_size"}:
                        yield name, day, req.params
            if "etf_share_size" in req.datasets and (now.hour, now.minute) == (9, 15):
                for day in scheduled_days(store, "open", now, 2)[1:]:
                    if not store.info("etf_share_size", day):
                        yield "etf_share_size", day, req.params
            if "margin_detail" in req.datasets:
                for day in scheduled_days(store, "margin", now, 1):
                    yield "margin_detail", day, req.params
            return
        if window:
            days = scheduled_days(store, window, now, req.days)
        else:
            days = [(end - timedelta(days=i)).strftime("%Y%m%d") for i in range(req.days)]
        if days and window == "close" and all(API_REGISTRY[n].mode == "mins" for n in req.datasets):
            # Retain failed dates even when they age out of the two-day refresh.
            for path in sorted(store.checked(".pending").glob("????????")):
                if path.name.isdigit() and path.name not in days:
                    days.append(path.name)
        for i, day in enumerate(days):
            for name in req.datasets:
                spec = API_REGISTRY.get(name)
                if window == "close" and i >= req.days and not store.checked(".pending", day, name).exists():
                    continue
                if not spec:
                    yield name, day, req.params
                    continue
                if i and spec.mode in ("static", "financial"):
                    continue
                if window == "reference" and name == "index_weight":
                    yield name, month_end(calendar(store), end), {}
                elif window == "reference" and name in ("sw_daily", "fina_indicator_vip"):
                    for j in range(7):
                        yield name, (end - timedelta(days=j)).strftime("%Y%m%d"), {}
                elif spec.mode == "financial" and not req.params:
                    source = spec.market + "_basic"
                    codes = store.snapshot([source]).table(source, columns=["ts_code"])["ts_code"]
                    existing = store.checked(spec.market, name).glob("*.parquet")
                    for code in sorted(set(codes) | {path.stem for path in existing}):
                        yield name, day, {"ts_code": code}
                else:
                    yield name, day, req.params

    async def download(self, name, day, params):
        spec = API_REGISTRY.get(name)
        args = dict(params)
        date = spec.date_param if spec else CATALOG[name].get("date")
        if date:
            if str(args.get(date, day)) != day:
                raise ValueError(f"{date} must match day")
            args[date] = day
        if spec and spec.mode == "financial" and set(params) == {"ts_code"}:
            args.update(start_date="20100101", end_date=day)
        if spec and spec.mode == "mins":
            if not args.get("ts_code"):
                raise ValueError("A custom minute query requires ts_code")
            points = grid(day, args.setdefault("freq", "1min" if name.endswith("_1min") else "15min"))
            args.setdefault("start_date", min(points))
            args.setdefault("end_date", max(points))
        requests = [args]
        if spec and spec.index_param and spec.index_param not in args:
            codes = self.tushare.index_codes[spec.market]
            requests = [args | {spec.index_param: code} for code in codes]
        frames = []
        empty = []
        for query in requests:
            data = await self.tushare.fetch(name, query, guard=self.admit)
            if data.empty:
                if spec and spec.index_param:
                    empty.append(query[spec.index_param])
                continue
            await asyncio.to_thread(_check_response, data, spec, query, date, day)
            frames.append(data)
        return await asyncio.to_thread(concat_frames, frames), empty

    async def minutes(self, spec, day, freq, target, details):
        store = self.tushare.store
        pending, dependency, volumes = await asyncio.to_thread(
            minute_requirements, store, spec.market, day, freq, details
        )
        exception = details.get("volume_exception")
        points = grid(day, freq)
        size = 6000 // len(points)
        checkpoint = store.state(target, day) / "partial"
        parts = []
        for i in range(0, len(pending), size):
            batch = pending[i : i + size]
            symbols = ",".join(batch)
            fingerprint = sha256((symbols + dependency).encode()).hexdigest()
            path = checkpoint / (fingerprint + ".parquet")
            frame = await asyncio.to_thread(read_batch, path, day, freq, batch, volumes, exception)
            if frame is not None:
                parts.append(frame)
                continue
            missing = batch
            frames = []
            for _ in range(2):
                args = {
                    "ts_code": ",".join(missing),
                    "freq": freq,
                    "start_date": min(points),
                    "end_date": max(points),
                }
                part = await self.tushare.query(
                    spec.endpoint or spec.name,
                    args,
                    spec.request_fields,
                    guard=self.admit,
                )
                if part.empty:
                    continue
                complete, missing = await asyncio.to_thread(
                    complete_rows, part, day, freq, missing, volumes, exception
                )
                frames.append(complete)
                if not missing:
                    break
            if missing:
                raise ValueError(
                    f"Incomplete {freq} grid or volume mismatch for {len(missing)} securities: {missing[:5]}"
                )
            frame = await asyncio.to_thread(save_batch, path, frames)
            parts.append(frame)
        if not parts:
            raise ValueError("Missing minute quotes")
        return await asyncio.to_thread(concat_frames, parts), checkpoint

    def publication_check(self, name, day, frame):
        """Keep a late or partial response out of the archive until a scheduled recheck."""
        store = self.tushare.store
        window = self.settings.window
        if not window or name not in {"adj_factor", "etf_share_size", "us_daily"}:
            return None
        reason = "awaiting_publication"
        details = {}
        if not frame.empty:
            if name == "etf_share_size":
                counts = frame.exchange.value_counts()
                markets = {k: int(counts.get(k, 0)) for k in ("SSE", "SZSE")}
                if (
                    all(markets.values())
                    and sum(markets.values()) == len(frame)
                    and not frame.ts_code.isna().any()
                    and not frame.ts_code.duplicated().any()
                ):
                    return None
                reason, details = "incomplete_etf_shares", {"exchange_rows": markets}
            elif name == "adj_factor" and window == "open":
                # The limit table includes non-stock instruments. Check only
                # previously seen factors and actual premarket securities.
                expected = set()
                for source in ("adj_factor", "stk_premarket"):
                    if store.info(source, day):
                        table = store.snapshot([source], day, day).table(source, day, columns=["ts_code"])
                        expected.update(table["ts_code"])
                missing = sorted(expected - set(frame.ts_code))
                if not missing and not frame.ts_code.duplicated().any() and not frame.ts_code.isna().any():
                    return None
                reason, details = "incomplete_factors", {"missing": missing}
            else:
                return None
        elif store.info(name, day):
            return {"error": f"Empty previously published dataset {name}"}

        retry = publication_retry(store, name, window, day, datetime.fromisoformat(self.started))
        if retry:
            return dict(details, status="pending", reason=reason, retry_at=retry.isoformat())
        return dict(details, error=f"Missing required publication {name}: {reason}")

    async def collect(self, name, day, params, freq=None):
        store = self.tushare.store
        spec = API_REGISTRY.get(name)
        target = f"{name}_{freq}" if freq and not name.endswith("_1min") else name
        part = partition(name, day, params)
        result = {"dataset": target, "day": part}
        if (
            spec
            and spec.market.startswith("a_")
            and (freq or spec.date_param == "trade_date")
            and await asyncio.to_thread(store.info, "trade_cal")
            and not (await asyncio.to_thread(calendar, store))[day]
        ):
            return dict(result, status="closed")
        details = {}
        if spec and spec.mode == "financial" and set(params) == {"ts_code"}:
            previous = await asyncio.to_thread(store.info, name, part) or {}
            if previous.get("cutoff", "") > day:
                raise ValueError("Cannot replace a newer financial history with an earlier cutoff")
            details["cutoff"] = day
        checkpoint = None
        if freq:
            frame, checkpoint = await self.minutes(spec, day, freq, target, details)
        else:
            frame, empty = await self.download(name, day, params)
            if empty:
                result["empty_codes"] = empty
                if (
                    spec
                    and spec.index_param
                    and await asyncio.to_thread(
                        _previously_published, store, name, part, spec.index_param, empty
                    )
                ):
                    return dict(result, error="Missing previously published codes")
            if frame.empty:
                if not params and self.settings.window:
                    wait = await asyncio.to_thread(self.publication_check, name, day, frame)
                    if wait:
                        return result | wait
                if not params and name in {
                    "stock_basic",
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
        frame = await asyncio.to_thread(validate, frame, spec, details=details)

        def publish():
            if not params:
                wait = self.publication_check(name, day, frame)
                if wait:
                    return result | wait
            if name == "margin_detail" and not params:
                counts = frame.ts_code.str[-2:].value_counts()
                markets = {market: int(counts.get(market, 0)) for market in ("SH", "SZ", "BJ")}
                if not all(markets.values()):
                    return dict(result, status="pending", exchange_rows=markets, rows=len(frame))
                details["exchange_rows"] = markets
            if exception := details.get("volume_exception"):
                check_tail_revisions(store, exception)
            info = store.publish(target, part, frame, started=self.started, **details)
            # The partition claim covers every generation of this frequency's partials.
            if checkpoint:
                for path in checkpoint.glob("*.parquet"):
                    path.unlink(missing_ok=True)
            return result | info

        return await asyncio.to_thread(publish)

    async def execute(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        if scheduled and self.skip_unconfigured_schedule(ctx):
            return
        now = collection.clock(ctx)
        self.validate(ctx, req, live=False)
        self.started = now.isoformat()
        self.admit = partial(guard, self.tushare.store) if scheduled else None
        results = []
        store = self.tushare.store
        # Planning reads calendars and snapshots lazily, including data from earlier steps.
        plan = self.plan(req, now)
        while item := await asyncio.to_thread(next, plan, None):
            name, day, params = item
            spec = API_REGISTRY.get(name)
            freqs = [None]
            if spec and spec.mode == "mins" and not params:
                freqs = ["1min"] if name.endswith("_1min") else ["5min", "15min"]
            pending = (
                store.checked(".pending", day, name)
                if self.settings.window and spec and spec.mode == "mins"
                else None
            )
            if pending:
                await asyncio.to_thread(atomic, pending, {"started": self.started})
            failed = False
            for freq in freqs:
                try:
                    with store.claim(name, partition(name, day, params)):
                        result = await self.collect(name, day, params, freq)
                except (ProviderError, ValueError, KeyError, FileNotFoundError) as error:
                    result = {"dataset": name, "day": day, "params": params, "error": str(error)}
                results.append(result)
                await asyncio.to_thread(store.observe, self.started, result)
                failed |= "error" in result
            if pending and not failed:
                pending.unlink(missing_ok=True)
                if not any(pending.parent.iterdir()):
                    pending.parent.rmdir()
        self.finish(ctx, results)


class DownloadSettings(WindowSettings, collection.FixedBatch[Batch]):
    pass


@register("scheduled_tushare_download")
class ScheduledDownload(Download):
    input_model = None
    settings_model = DownloadSettings
