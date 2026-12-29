"""Validate a request and dispatch one historical batch."""

from reme_app import register

from finance_mcp.plugins.finance.data.tushare import Market
from finance_mcp.plugins.finance.data.tushare.collection.history import History
from finance_mcp.plugins.finance.schema import TushareBatch, TushareDownloadSettings, TushareWindowSettings

from .. import collection
from .base import TushareCollectionStep


@register("tushare_download_step")
class TushareDownloadStep(TushareCollectionStep):
    input_model = TushareBatch
    settings_model = TushareWindowSettings

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        if scheduled and self.skip_unconfigured_schedule(ctx):
            return ctx.values.get("tushare_results", [])
        self.validate(req, live=False)
        store = Market.from_resource(ctx.paths.resource)
        history = History(self.tushare, store, collection.clock(ctx), self.settings.window, scheduled)
        results = await history.collect(req.datasets, day=req.day, days=req.days, params=req.params)
        return self.finish(ctx, results)


@register("scheduled_tushare_download_step")
class ScheduledTushareDownloadStep(TushareDownloadStep):
    input_model = None
    settings_model = TushareDownloadSettings
