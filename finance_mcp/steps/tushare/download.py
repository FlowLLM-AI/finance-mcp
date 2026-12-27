"""Validate a request and dispatch one historical batch."""

from typing import Literal

from reme.app import Settings, register

from ...components.tushare.collection.history import History
from ...components.tushare.store import Market
from ..shared import collection
from .base import Batch, TushareStep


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
class Download(TushareStep):
    input_model = Batch
    settings_model = WindowSettings

    async def run(self, ctx):
        req, scheduled = collection.resolve_batch(ctx, self.settings)
        if scheduled and self.skip_unconfigured_schedule(ctx):
            return ctx.values.get("tushare_results", [])
        self.validate(req, live=False)
        store = Market.from_resource(ctx.paths.resource)
        history = History(self.tushare, store, collection.clock(ctx), self.settings.window, scheduled)
        results = await history.collect(req.datasets, day=req.day, days=req.days, params=req.params)
        return self.finish(ctx, results)


class DownloadSettings(WindowSettings, collection.FixedBatch[Batch]):
    pass


@register("scheduled_tushare_download")
class ScheduledDownload(Download):
    input_model = None
    settings_model = DownloadSettings
