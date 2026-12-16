from flowllm import BaseStep, Request, register
from pydantic import Field

from ..components.connector import source
from ..data import CleanupRequest


class Cleanup(Request):
    connector: str
    dry_run: bool = True
    limit: int = Field(default=100, ge=1, le=1000)


@register("cleanup_step")
class CleanupStep(BaseStep):
    input_model = Cleanup
    connector: str
    dry_run: bool

    async def execute(self):
        ctx = self.context
        req = (
            ctx.request
            if ctx.execution["phase"] == "call"
            else Cleanup(connector=self.connector, dry_run=self.dry_run)
        )
        src = await source(ctx, req.connector)
        params = CleanupRequest(
            retention_days=src.settings.get("retention_days"), dry_run=req.dry_run, limit=req.limit
        )
        ctx.response.answer = (await src.connector.cleanup(params, ports=src.ports)).model_dump(mode="json")
