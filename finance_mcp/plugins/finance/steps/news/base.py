"""Resolve sources against the providers bound to this job."""

from functools import cached_property

from reme_app import FlowError, Ref

from finance_mcp.plugins.finance.components.news import BaseNews
from finance_mcp.plugins.finance.data.news import Archive
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES

from .. import DataStep, collection


class NewsStep(DataStep):
    providers = Ref(BaseNews, many=True)

    @cached_property
    def sources(self):
        return collection.by_key(self.providers)

    def has_source(self, key):
        return key in SOURCES and key in self.sources

    def archive(self, ctx, key):
        if not self.has_source(key):
            raise FlowError("not_found")
        return Archive(ctx.paths.resource / "news", key)
