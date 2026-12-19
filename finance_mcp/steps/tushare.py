"""Market jobs. Provider credentials come only from the service environment."""

import asyncio
import json
from datetime import datetime, timedelta

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field

from ..tushare import Market
from ..tushare.api import API_REGISTRY
from ..tushare.collect import CATALOG, SHANGHAI, collect, open_day
from ..tushare.live import WINDOWS, capture
from ..utils.http import ProviderError

__all__ = ["Catalog", "Coverage", "Download", "Read", "Realtime"]


class Selection(Request):
    dataset: str
    partition: str = "static"


class Query(Selection):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=2000)
    columns: list[str] | None = None


class Batch(Request):
    datasets: list[str] = Field(min_length=1)
    day: str | None = Field(default=None, pattern=r"^[0-9]{8}$")
    days: int = Field(default=1, ge=1, le=3660)
    params: dict[str, str | int | float | bool | list[str] | list[int]] = Field(default_factory=dict)


class MarketStep(BaseStep):
    @property
    def store(self):
        path = self.context.app.paths.resource / "tushare"
        if path.resolve() != path:
            raise FlowError("invalid_path")
        return Market(path)

    def check(self, name):
        ctx = self.context
        if name not in CATALOG or not ctx.caller.allows(ctx.execution["job"], target=name):
            raise FlowError("not_found")


@register("tushare_catalog")
class Catalog(MarketStep):
    async def execute(self):
        ctx = self.context
        ctx.response.answer = {
            k: v for k, v in CATALOG.items() if ctx.caller.allows(ctx.execution["job"], target=k)
        }


@register("tushare_download")
class Download(MarketStep):
    batch: dict
    input_model = Batch
    live = False

    async def execute(self):
        ctx = self.context
        now = datetime.now(SHANGHAI)
        if getattr(self, "capture_live", False):
            etf = getattr(self, "etf", False)
            for endpoint in ("rt_etf_k", "rt_etf_min") if etf else ("rt_k", "rt_min"):
                self.check(endpoint)
            if open_day(self.store, now.strftime("%Y%m%d")) is not True:
                return
            ctx.response.answer = await capture(self.store, now, etf=etf)
            return
        req = Batch.model_validate(self.batch) if hasattr(self, "batch") else ctx.request
        end = datetime.strptime(req.day, "%Y%m%d") if req.day else now
        if self.live and (req.days != 1 or end.date() != now.date()):
            raise FlowError("invalid_request", "Live requests must use today")
        for name in req.datasets:
            self.check(name)
            if set(req.params) - set(CATALOG[name]["params"]):
                raise FlowError("invalid_request", f"Unexpected parameters for {name}")
            if CATALOG[name]["live"] != self.live:
                raise FlowError("invalid_request", "Wrong collection mode")
        results = []
        for i in reversed(range(req.days)):
            day = (end - timedelta(days=i)).strftime("%Y%m%d")
            for name in req.datasets:
                spec = API_REGISTRY.get(name)
                if i and spec and spec.mode in ("static", "financial"):
                    continue
                params = [req.params]
                if spec and spec.mode == "financial" and not req.params:
                    source = spec.market + "_basic"
                    codes = self.store.snapshot([source]).table(source, columns=["ts_code"])
                    params = [{"ts_code": c} for c in sorted(set(codes["ts_code"]))]
                for args in params:
                    try:
                        results.append(await collect(self.store, name, day, args, realtime=self.live))
                    except (ProviderError, ValueError, KeyError, FileNotFoundError) as error:
                        results.append({"dataset": name, "day": day, "params": args, "error": str(error)})
        ctx.response.answer = results
        if any("error" in r for r in results):
            ctx.response.metadata["failures"] = [r for r in results if "error" in r]
            raise FlowError("collection_failed", "One or more partitions failed")


@register("tushare_realtime")
class Realtime(Download):
    live = True


@register("tushare_coverage")
class Coverage(MarketStep):
    input_model = Selection

    async def execute(self):
        req = self.context.request
        self.check(WINDOWS.get(req.dataset, req.dataset))
        info = self.store.info(req.dataset, req.partition)
        ok = bool(
            info
            and await asyncio.to_thread(
                self.store.verify, self.store.folder(req.dataset, req.partition), info["revision"]
            )
        )
        self.context.response.answer = {"complete": ok, "partition": info}


@register("tushare_read")
class Read(MarketStep):
    input_model = Query

    async def execute(self):
        req = self.context.request
        self.check(WINDOWS.get(req.dataset, req.dataset))
        store = self.store
        info = store.info(req.dataset, req.partition)
        if not info:
            raise FlowError("not_found")

        def load():
            import polars as pl

            path = store.folder(req.dataset, req.partition) / (info["revision"] + ".parquet")
            if not store.verify(path.parent, info["revision"]):
                raise FlowError("invalid_path")
            query = pl.scan_parquet(path).slice(req.offset, req.limit)
            if req.columns:
                query = query.select(req.columns)
            return json.loads(query.collect().write_json())

        self.context.response.answer = {"partition": info, "rows": await asyncio.to_thread(load)}
