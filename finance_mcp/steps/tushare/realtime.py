"""Validate a manual snapshot or a scheduled market session."""

from typing import Literal

from reme.app import FlowError, Settings, register

from ...components.tushare.collection.realtime import LiveSession, snapshot
from ..shared import collection
from .base import Batch, TushareStep


@register("tushare_realtime")
class Realtime(TushareStep):
    input_model = Batch

    async def run(self, ctx):
        now = collection.clock(ctx)
        req = ctx.request
        self.validate(req, live=True)
        day = now.strftime("%Y%m%d")
        if req.days != 1 or req.day not in (None, day):
            raise FlowError("invalid_request", "Live requests must use today")
        results = await snapshot(self.tushare, req.datasets, day, req.params)
        return self.finish(ctx, results)


class LiveSettings(Settings):
    market: Literal["a_stock", "a_etf"]


@register("scheduled_tushare_realtime")
class ScheduledRealtime(TushareStep):
    settings_model = LiveSettings

    async def run(self, ctx):
        now = collection.clock(ctx)
        if self.skip_unconfigured_schedule(ctx):
            return []
        etf = self.settings.market == "a_etf"
        prefix = "rt_etf" if etf else "rt"
        for suffix in ("_min", "_min_daily"):
            self.check(prefix + suffix)
        session = LiveSession(self.tushare, self.settings.market, now.strftime("%Y%m%d"))
        return self.finish(ctx, await session.collect(now))
