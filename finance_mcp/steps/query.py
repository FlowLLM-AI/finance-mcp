import asyncio
from base64 import b64encode

from flowllm import BaseStep, FlowError, Ref, Request, register
from pydantic import Field

from ..components.connector import parse_date, source
from ..components.search import BaseSearch
from ..data import ResourceKey
from ..data.checkpoint import clipped
from ..providers import ProviderError


class Search(Request):
    query: str = Field(min_length=1, max_length=10000)


@register("web_search_step")
class WebSearchStep(BaseStep):
    input_model = Search
    search = Ref(BaseSearch)

    async def execute(self):
        ctx = self.context
        try:
            answer, metadata = await self.search.search(ctx.request.query)
        except ProviderError as exc:
            raise FlowError(exc.code) from None
        ctx.response.answer = answer
        ctx.response.metadata.update(metadata)


class DataList(Request):
    connector: str
    start: str | None = None
    end: str | None = None
    limit: int = Field(default=50, ge=1, le=500)
    cursor: int = Field(default=0, ge=0)


@register("data_list_step")
class DataListStep(BaseStep):
    input_model = DataList

    async def execute(self):
        ctx = self.context
        req = ctx.request
        src = await source(ctx, req.connector)
        try:
            start = parse_date(req.start) if req.start is not None else None
            end = parse_date(req.end) if req.end is not None else None
            a = start.timestamp() if start else -1e15
            b = end.timestamp() if end else 1e15
        except (ValueError, OverflowError):
            raise FlowError("invalid_request", "invalid date") from None
        if b <= a:
            raise FlowError("invalid_request", "end must be after start")
        items = await asyncio.to_thread(src.store.items, a, b, req.limit + 1, req.cursor)
        covered = {}
        for mode in ("backfill", "incremental"):
            checkpoint = await src.store.load(src.stream + "/" + mode)
            intervals = checkpoint.covered
            if intervals:
                bounds = start or intervals[0][0], end or intervals[-1][1]
                intervals = clipped(bounds, intervals)
            covered[mode] = [(left.isoformat(), right.isoformat()) for left, right in intervals]
        ctx.response.answer = {
            "items": [s.model_dump(mode="json") for s in items[: req.limit]],
            "next_cursor": req.cursor + req.limit if len(items) > req.limit else None,
            "covered": covered,
        }
        ctx.response.metadata["notes"] = src.notes


class Read(Request):
    connector: str
    source_id: str = Field(pattern=r"\S")
    revision: str = Field(pattern=r"\S")


@register("data_read_step")
class DataReadStep(BaseStep):
    input_model = Read

    async def execute(self):
        ctx = self.context
        src = await source(ctx, ctx.request.connector)
        saved = await asyncio.to_thread(src.store.find, ResourceKey(**ctx.request.model_dump()))
        if not saved:
            raise FlowError("not_found")
        try:
            body = await src.storage.read(saved)
            if isinstance(body, bytes):
                ctx.response.metadata["encoding"] = "base64"
                body = b64encode(body).decode("ascii")
            ctx.response.answer = body
        except (ValueError, OSError):
            raise FlowError("resource_unavailable") from None
        ctx.response.metadata.update(notes=src.notes, resource=saved.model_dump(mode="json"))
