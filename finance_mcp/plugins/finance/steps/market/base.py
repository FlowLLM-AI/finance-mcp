"""Validate the full batch against the configured data sources before any requests."""

from functools import cached_property

from reme_app import FlowError, Ref

from finance_mcp.plugins.finance.components.market import BaseMarket
from finance_mcp.plugins.finance.data.market import Series
from finance_mcp.plugins.finance.resources.market.catalog import CATALOG, valid_symbol

from .. import DataStep, collection


class MarketStep(DataStep):
    providers = Ref(BaseMarket, many=True)

    @cached_property
    def sources(self):
        return collection.by_key(self.providers)

    def targets(self, ctx, names, symbols=None, *, mode=None):
        if not names or (symbols is not None and len(names) != 1):
            raise FlowError("invalid_request", "Specify symbols for exactly one dataset")
        result = []
        for name in dict.fromkeys(names):
            spec = CATALOG.get(name)
            if (
                not spec
                or (mode == "live" and not spec.live)
                or (mode == "history" and spec.frequency == "spot")
            ):
                raise FlowError("invalid_request", "Unknown dataset or unsupported operation")
            if name not in self.sources:
                raise FlowError("not_found")
            for symbol in dict.fromkeys(symbols or spec.symbols):
                if not valid_symbol(name, symbol):
                    raise FlowError("invalid_request", "Invalid symbol")
                series = Series(ctx.paths.resource / "market", name, symbol)
                result.append((self.sources[name], series))
        return result

    def downloads(self, ctx, names, symbols, *, mode, scheduled):
        selected = self.targets(ctx, names, symbols, mode=mode)
        result = []
        for provider, series in selected:
            if provider.enabled:
                result.append((provider, series))
            elif not scheduled:
                raise FlowError("dataset_disabled", series.dataset)
        return result
