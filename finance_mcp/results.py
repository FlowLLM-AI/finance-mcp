"""Shared read contract. Each research application owns its published files."""

import asyncio
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field

from .utils.files import atomic, lock_directory, read

__all__ = ["Result", "ResultCatalog"]


class Selection(Request):
    version: str = Field(pattern="^[0-9a-f]{32}$")
    pool: str = Field(pattern="^[a-z0-9_]+$")
    ema: int | None = Field(default=None, ge=0, lt=100)
    top: int = Field(ge=1, le=100)
    day: str | None = Field(default=None, pattern="^[0-9]{8}$")


class Publication:
    def __init__(self, workspace, view, batch, slot, day):
        self.root = Path(workspace) / "published"
        self.version = uuid4().hex
        self.path = self.root / self.version
        self.path.mkdir(parents=True)
        self.entry = {"view": view, "batch": batch, "slot": slot, "day": str(day), "version": self.version}

    def publish(self, *, pools, emas, tops, group=(), **metadata):
        entry = dict(self.entry, pools=pools, emas=emas, tops=tops, **metadata)
        index = self.root / "catalog.json"
        with lock_directory(self.root):
            atomic(self.path / "manifest.json", entry)
            pending = None
            batch = [entry]
            if group:
                if entry["slot"] not in group or len(group) != len(set(group)):
                    raise ValueError("Invalid publication group")
                key = [entry[k] for k in ("view", "batch", "day", "pools", "emas", "tops")]
                digest = hashlib.sha256(json.dumps([key, sorted(group)]).encode()).hexdigest()
                pending = self.root / "pending" / (digest + ".json")
                ready = read(pending, {})
                ready[entry["slot"]] = entry
                atomic(pending, ready)
                if set(ready) != set(group):
                    return dict(entry, pending=sorted(set(group) - set(ready)))
                batch = list(ready.values())

            def identity(r):
                return r["view"], r["batch"], r["slot"], r["day"]

            items = {identity(item): item for item in read(index, [])}
            items.update((identity(item), item) for item in batch)
            atomic(index, sorted(items.values(), key=lambda r: r["day"], reverse=True))
            if pending is not None:
                pending.unlink()
        return entry


@register("result_catalog")
class ResultCatalog(BaseStep):
    async def execute(self):
        ctx = self.context
        ctx.response.answer = read(ctx.app.paths.workspace / "published/catalog.json", [])


def load(root, view, selection):
    import polars as pl

    q = selection
    folder = root / q.version
    item = next((row for row in read(root / "catalog.json", []) if row["version"] == q.version), None)
    if (
        not item
        or item["view"] != view
        or q.pool not in item["pools"]
        or q.ema not in item["emas"]
        or q.top not in item["tops"]
    ):
        raise FlowError("not_found")
    if view == "backtest":
        path = folder / f"{q.pool}-{q.ema}-{q.top}"
        daily = read(path / "daily.json", [])
        day = q.day or daily[-1]["trade_date"]
        result = {"daily": daily, "day": day}
        for name in ("positions", "orders"):
            rows = pl.scan_parquet(path / f"{name}.parquet").filter(pl.col("trade_date") == day).collect()
            result[name] = json.loads(rows.write_json())
        return result
    rows = (
        pl.scan_parquet(folder / "rankings.parquet")
        .filter((pl.col("pool") == q.pool) & (pl.col("ema_percent") == q.ema) & (pl.col("rank") <= q.top))
        .collect()
    )
    return {"rows": json.loads(rows.write_json()), "summary": read(folder / "summary.json", {})}


@register("research_result")
class Result(BaseStep):
    view: str
    input_model = Selection

    async def execute(self):
        ctx = self.context
        ctx.response.answer = await asyncio.to_thread(
            load, ctx.app.paths.workspace / "published", self.view, ctx.request
        )
