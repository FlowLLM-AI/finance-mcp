"""Validate a manual snapshot or a scheduled market session."""

from reme_app import FlowError, JobContext, register

from finance_mcp.plugins.finance.data.tushare import Market
from finance_mcp.plugins.finance.data.tushare.collection.realtime import LiveSession, snapshot
from finance_mcp.plugins.finance.schema import TushareBatch, TushareLiveSettings

from .. import collection
from .base import TushareCollectionStep, check_dataset


@register("tushare_realtime_step")
class TushareRealtimeStep(TushareCollectionStep):
    input_model = TushareBatch

    async def run(self, ctx: JobContext[TushareBatch]):
        now = collection.clock(ctx)
        req = ctx.request
        self.validate(req, live=True)
        day = now.strftime("%Y%m%d")
        if req.days != 1 or req.day not in (None, day):
            raise FlowError("invalid_request", "Live requests must use today")
        store = Market.from_resource(ctx.paths.resource)
        results = await snapshot(self.tushare, store, req.datasets, day, req.params)
        return self.finish(ctx, results)


@register("scheduled_tushare_realtime_step")
class ScheduledTushareRealtimeStep(TushareCollectionStep):
    settings_model = TushareLiveSettings

    async def run(self, ctx):
        now = collection.clock(ctx)
        if self.skip_unconfigured_schedule(ctx):
            return []
        etf = self.settings.market == "a_etf"
        prefix = "rt_etf" if etf else "rt"
        for suffix in ("_min", "_min_daily"):
            check_dataset(prefix + suffix)
        store = Market.from_resource(ctx.paths.resource)
        session = LiveSession(self.tushare, store, self.settings.market, now.strftime("%Y%m%d"))
        return self.finish(ctx, await session.collect(now))
