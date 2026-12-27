"""Validate the full batch against the configured data sources before any requests."""

from reme.app import FlowError, Ref

from finance_mcp.core.steps.collection import DataStep, by_key

from ..components.base import BaseMarket
from ..data.store import Series
from ..resources.catalog import CATALOG, valid_symbol


class MarketStep(DataStep):
    providers = Ref(BaseMarket, many=True)

    def targets(self, ctx, names, symbols=None, *, mode=None):
        if not names or (symbols is not None and len(names) != 1):
            raise FlowError("invalid_request", "Specify symbols for exactly one dataset")
        providers = by_key(self.providers)
        result = []
        for name in dict.fromkeys(names):
            spec = CATALOG.get(name)
            if (
                not spec
                or (mode == "live" and not spec.live)
                or (mode == "history" and spec.frequency == "spot")
            ):
                raise FlowError("invalid_request", "Unknown dataset or unsupported operation")
            if name not in providers:
                raise FlowError("not_found")
            for symbol in dict.fromkeys(symbols or spec.symbols):
                if not valid_symbol(name, symbol):
                    raise FlowError("invalid_request", "Invalid symbol")
                series = Series(ctx.paths.resource / "market", name, symbol)
                result.append((providers[name], series))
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
