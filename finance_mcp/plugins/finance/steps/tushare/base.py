"""Provider access and per-batch validation for configured Tushare datasets."""

from reme_app import FlowError, Ref

from finance_mcp.plugins.finance.components.tushare import BaseTushare
from finance_mcp.plugins.finance.data.tushare.collection.roster import backfill_summary
from finance_mcp.plugins.finance.resources.tushare.api import CATALOG

from .. import DataStep


def check_dataset(name: str) -> None:
    if name not in CATALOG:
        raise FlowError("not_found")


class TushareCollectionStep(DataStep):
    tushare = Ref(BaseTushare)

    def skip_unconfigured_schedule(self, ctx):
        if self.tushare.configured:
            return False
        ctx.metadata["skipped"] = "missing_tushare_token"
        return True

    def validate(self, req, *, live):
        for name in req.datasets:
            check_dataset(name)
            if set(req.params) - set(CATALOG[name]["params"]):
                raise FlowError("invalid_request", f"Unexpected parameters for {name}")
            if CATALOG[name]["live"] != live:
                raise FlowError("invalid_request", "Wrong collection mode")

    def finish(self, ctx, results):
        batch = ctx.values.setdefault("tushare_results", [])
        batch.extend(results)
        if history := [item for item in batch if item.get("backfill")]:
            ctx.metadata["history_backfill"] = backfill_summary(history)
        failures = [item for item in batch if "error" in item and not item.get("backfill")]
        if failures:
            ctx.metadata["completed"] = [
                item for item in batch if "error" not in item and not item.get("backfill")
            ]
            ctx.metadata["failures"] = failures
            raise FlowError("collection_failed", "One or more partitions failed")
        return batch
