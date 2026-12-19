"""Capture each closed bar once. Readers pin the opening and all preceding bars."""

import asyncio
from datetime import datetime

from . import client
from .api import API_REGISTRY
from .collect import SHANGHAI, slots

SLOTS = slots(15)
WINDOWS = {
    f"{prefix}_{slot}": prefix + ("_k" if slot == "0930" else "_min")
    for prefix in ("rt", "rt_etf")
    for slot in SLOTS
}


async def capture(store, now, etf=False, threshold=0.8):
    import pandas as pd

    day = now.strftime("%Y%m%d")
    prefix = "rt_etf" if etf else "rt"
    table = "etf_basic" if etf else "stock_basic"
    basic = store.snapshot([table]).table(table)
    codes = sorted(
        c
        for c, s in basic.select("ts_code", "list_status").iter_rows()
        if s == "L" and c.endswith((".SH", ".SZ"))
    )
    due = [s for s in SLOTS if s <= now.strftime("%H%M")]
    if not codes or not due:
        return []
    slot = due[-1]
    target = datetime.strptime(day + slot, "%Y%m%d%H%M").replace(tzinfo=SHANGHAI)
    if (now - target).total_seconds() >= 600:
        return []
    name = f"{prefix}_{slot}"
    if store.info(name, day):
        return []
    opening = slot == "0930"
    parts = []
    endpoint = WINDOWS[name]
    if opening:
        # Opening snapshots support exchange wildcards. The timestamp is opt-in.
        symbols = sorted({code[0] + "*" + code[-3:] for code in codes})
    else:
        symbols = [",".join(codes[i : i + 900]) for i in range(0, len(codes), 900)]
    for symbol in symbols:
        args = {"ts_code": symbol}
        if not opening:
            args["freq"] = "15MIN"
        part = await client.query(endpoint, args, API_REGISTRY[endpoint].request_fields)
        if not part.empty:
            parts.append(part)
    if not parts:
        return []
    frame = pd.concat(parts, ignore_index=True).rename(columns={"time": "trade_time", "code": "ts_code"})
    times = pd.to_datetime(frame.trade_time, errors="coerce")
    use = (
        frame.ts_code.isin(codes)
        & times.dt.strftime("%Y%m%d").eq(day)
        & times.le(datetime.now(SHANGHAI).replace(tzinfo=None))
    )
    if opening:
        use &= times.ge(target.replace(tzinfo=None)) & frame.open.gt(0) & frame.pre_close.gt(0)
    else:
        use &= (
            times.dt.strftime("%H%M%S").eq(slot + "00")
            & frame.close.gt(0)
            & frame.vol.ge(0)
            & frame.amount.ge(0)
        )
        frame["freq"] = "15min"
    frame = frame.loc[use, :].drop_duplicates("ts_code", keep="last")
    coverage = len(frame) / len(codes)
    if coverage < threshold:
        raise ValueError(f"Insufficient coverage {coverage:.3f} for {name}")
    return [await asyncio.to_thread(store.publish, name, day, frame, coverage=coverage, expected=len(codes))]
