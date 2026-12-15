from importlib.resources import files
from typing import Literal

from flowllm import BaseStep, FlowError, Request
from pydantic import model_validator

from ..components.connector import sources
from ..data.models import segment


class Notes(Request):
    language: Literal["en", "zh"] = "en"
    provider: str | None = None
    dataset: str | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.dataset and not self.provider:
            raise ValueError("provider required")
        for v in [self.provider, self.dataset]:
            if v is not None:
                segment(v)
        return self


def notes(provider, dataset=None, language="en"):
    folder = files("finance_mcp").joinpath("builtin", "experience", segment(provider))
    result = []
    for name in ["README", *([segment(dataset)] if dataset else [])]:
        versions = ("zh", "en") if language == "zh" else ("en",)
        for version in versions:
            suffix = "_ZH.md" if version == "zh" else ".md"
            doc = folder.joinpath(name + suffix)
            if doc.is_file():
                result.append({"name": name, "language": version, "markdown": doc.read_text(encoding="utf8")})
                break
    return result


class NotesStep(BaseStep):
    input_model = Notes

    async def execute(self):
        ctx = self.context
        req = ctx.request
        allowed = sources(ctx)
        if not req.provider:
            ctx.response.answer = [
                dict(connector=s.name, **s.notes, has_notes=bool(notes(**s.notes, language=req.language)))
                for s in allowed
            ]
            return
        if not any(
            s.notes["provider"] == req.provider and (not req.dataset or s.notes["dataset"] == req.dataset)
            for s in allowed
        ):
            raise FlowError("not_found")
        ctx.response.answer = notes(req.provider, req.dataset, req.language)
