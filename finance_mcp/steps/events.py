import asyncio

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field

from ..components import InboxHook
from ..components.connector import sources
from ..data.delivery import deliver


@register("recover_runs_step")
class RecoverRunsStep(BaseStep):
    async def execute(self):
        async for src in sources(self.context):
            await asyncio.to_thread(src.store.recover)


@register("deliver_events_step")
class DeliverEventsStep(BaseStep):
    async def execute(self):
        count = 0
        async for src in sources(self.context):
            for event in await src.store.pending(limit=getattr(self, "limit", 100)):
                count += int(await deliver(src.ports, event))
        self.context.response.answer = {"delivered": count}


class ListInbox(Request):
    limit: int = Field(default=50, ge=1, le=500)
    unread: bool = True


@register("inbox_list_step")
class InboxListStep(BaseStep):
    input_model = ListInbox

    async def execute(self):
        ctx = self.context
        allowed = {s.name: s async for s in sources(ctx)}

        def visible(metadata):
            src = allowed.get(metadata["connector"])
            return src is not None and src.can_access_run(ctx.caller, metadata["run_id"])

        inbox = InboxHook(ctx.app.paths.workspace)
        ctx.response.answer = await asyncio.to_thread(
            inbox.list, ctx.request.limit, ctx.request.unread, visible
        )


class Ack(Request):
    event_id: str = Field(pattern="^collection[.]finished/[a-f0-9]{32}$")


@register("inbox_ack_step")
class InboxAckStep(BaseStep):
    input_model = Ack

    async def execute(self):
        ctx = self.context
        event_id = ctx.request.event_id
        run_id = event_id.split("/")[1]
        async for src in sources(ctx):
            if not src.can_access_run(ctx.caller, run_id):
                continue
            if isinstance(src.hook, InboxHook) and src.store.result(run_id):
                if not src.hook.ack(event_id):
                    break
                src.store.consume(event_id)
                ctx.response.answer = {"acknowledged": True}
                return
        raise FlowError("not_found")
