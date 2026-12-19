"""Direct and scheduled collection share the same request and validation rules."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from ..utils.files import atomic
from . import client
from .api import API_REGISTRY

if TYPE_CHECKING:
    import pandas as pd

SHANGHAI = ZoneInfo("Asia/Shanghai")
CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text())


def slots(step):
    return [
        f"{m // 60:02d}{m % 60:02d}"
        for m in (570, *range(570 + step, 691, step), *range(780 + step, 901, step))
    ]


def grid(day, freq):
    date = datetime.strptime(day, "%Y%m%d").date()
    return {f"{date} {s[:2]}:{s[2:]}:00" for s in slots(1 if freq == "1min" else 15)}


def minute_gaps(frame, day, freq, codes):
    expected = grid(day, freq)
    values = frame[["open", "high", "low", "close", "vol", "amount"]]
    valid = (values.ge(0) & values.lt(float("inf")) & values.notna()).all(axis=1)
    bars = frame.high.ge(frame[["open", "close", "low"]].max(axis=1)) & frame.low.le(
        frame[["open", "close", "high"]].min(axis=1)
    )
    valid &= (
        (bars | frame.trade_time.str.endswith("09:30:00"))
        & frame.freq.eq(freq)
        & frame.trade_time.isin(expected)
    )
    valid &= ~frame.duplicated(["ts_code", "trade_time"], keep=False)
    summary = valid.groupby(frame.ts_code).agg(["size", "sum"])
    good = summary.index[(summary["size"] == len(expected)) & (summary["sum"] == len(expected))]
    return sorted(set(codes) - set(good))


def open_day(store, day):
    """Missing calendars must not turn a failed collection into a holiday."""
    if not store.info("trade_cal"):
        return None
    import polars as pl

    dates = store.snapshot(["trade_cal"]).table("trade_cal")
    if "exchange" in dates:
        dates = dates.filter(pl.col("exchange") == "SSE")
    row = dates.filter(pl.col("cal_date").cast(pl.String) == day)
    return bool(int(row["is_open"].item())) if len(row) == 1 else None


async def minutes(store, spec, day) -> tuple[pd.DataFrame, list[Path]]:
    import pandas as pd

    source = "daily" if spec.market == "cn" else "fund_daily"
    codes = set(store.snapshot([source], day, day).table(source, day, ["ts_code"])["ts_code"])
    codes = {c for c in codes if c.endswith((".SH", ".SZ"))}
    if spec.market == "cn_etf":
        etfs = store.snapshot(["etf_basic"]).table("etf_basic", columns=["ts_code"])
        codes.intersection_update(etfs["ts_code"])
    freq = "1min" if spec.name.endswith("_1min") else "15min"
    points = grid(day, freq)
    batch = 6000 // len(points)
    frames: list[pd.DataFrame] = []
    pending = sorted(codes)
    if store.info(spec.name, day):
        cached = pd.read_parquet(store.snapshot([spec.name], day, day).path(spec.name, day))
        pending = minute_gaps(cached, day, freq, codes)
        frames.append(cached.loc[cached.ts_code.isin(codes - set(pending)), :])
    checkpoint = store.folder(spec.name, day) / "partial"
    saved = []
    for i in range(0, len(pending), batch):
        subset = pending[i : i + batch]
        symbols = ",".join(subset)
        path = checkpoint / (sha256(symbols.encode()).hexdigest() + ".parquet")
        if path.is_file() and not path.is_symlink():
            part = pd.read_parquet(path)
        else:
            part = await client.query(
                spec.endpoint or spec.name,
                {"ts_code": symbols, "freq": freq, "start_date": min(points), "end_date": max(points)},
                spec.request_fields,
            )
            if part.empty:
                continue
            part = part[part.ts_code.isin(subset)].assign(freq=freq)
            if not minute_gaps(part, day, freq, subset):
                atomic(path, part.to_parquet(index=False))
        saved.append(path)
        frames.append(part)
    if not frames:
        raise ValueError("Missing minute quotes")
    frame = pd.concat(frames, ignore_index=True)
    missing = minute_gaps(frame, day, freq, codes)
    if missing:
        raise ValueError(f"Incomplete minute grid for {len(missing)} securities: {missing[:5]}")
    return frame, saved


async def collect(store, name, day, params, *, realtime=False):
    import pandas as pd

    spec = API_REGISTRY.get(name)
    meta = CATALOG[name]
    if meta["live"] != realtime:
        raise ValueError("Wrong collection mode")
    if (
        spec
        and spec.market in ("cn", "cn_etf")
        and ((spec.mode == "mins" and not params) or spec.date_param == "trade_date")
        and open_day(store, day) is False
    ):
        return {"dataset": name, "day": day, "status": "closed"}
    saved = []
    partition = day
    if spec and spec.mode == "mins" and not params:
        frame, saved = await minutes(store, spec, day)
    else:
        args = dict(params)
        if spec and spec.mode == "mins":
            if not args.get("ts_code"):
                raise ValueError("A custom minute query requires ts_code")
            date = datetime.strptime(day, "%Y%m%d").date()
            args.setdefault("freq", "1min" if name.endswith("_1min") else "15min")
            args.setdefault("start_date", f"{date} 09:30:00")
            args.setdefault("end_date", f"{date} 15:00:00")
        if spec and spec.mode == "static":
            partition = "static"
        date_field = spec.date_param if spec else meta.get("date")
        if date_field:
            if date_field in args and str(args[date_field]) != day:
                raise ValueError(f"{date_field} must match day")
            args[date_field] = day
        if spec and spec.mode == "financial":
            partition = params["ts_code"]
        if params and (not spec or spec.mode != "financial" or set(params) != {"ts_code"}):
            suffix = sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()[:16]
            partition = f"{partition}-{suffix}"
        frames = []
        variants = spec.request_variants if spec else ((),)
        variants = [v for v in variants if all(args.get(k, value) == value for k, value in v)] or [()]
        for variant in variants:
            data = await client.query(
                (spec.endpoint or name) if spec else name,
                dict(args, **dict(variant)),
                spec.request_fields if spec else (),
                paginated=spec.paginated if spec else meta.get("pages", False),
            )
            if not data.empty:
                frames.append(data)
        if not frames:
            if (
                name
                in (
                    "stock_basic",
                    "trade_cal",
                    "namechange",
                    "daily",
                    "adj_factor",
                    "daily_basic",
                    "stk_limit",
                    "bak_basic",
                )
                and not params
            ):
                raise ValueError(f"Empty required dataset {name}")
            return {"dataset": name, "day": day, "status": "empty"}
        frame = pd.concat(frames, ignore_index=True)
        if spec and spec.mode == "mins":
            frame["freq"] = args["freq"]
        if spec and set(spec.request_fields) - set(frame.columns):
            raise ValueError(f"Incomplete schema for {name}")
        if date_field in frame and not frame[date_field].astype(str).eq(day).to_numpy().all():
            raise ValueError("Provider returned a different date")
    if spec and spec.sort_fields:
        frame = frame.sort_values(list(spec.sort_fields), kind="stable").reset_index(drop=True)
    published = await asyncio.to_thread(store.publish, name, partition, frame)
    for path in saved:
        path.unlink(missing_ok=True)
    return published
