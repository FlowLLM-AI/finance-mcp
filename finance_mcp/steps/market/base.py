"""Resolve permitted datasets and symbols before creating any provider requests."""

from flowllm import FlowError

from ...components.market.base import BaseMarket
from ...components.market.catalog import CATALOG, valid_symbol
from ...components.market.store import Series
from ..shared.collection import providers


def allowed(ctx, name, symbol):
    job = ctx.execution["job"]
    return ctx.caller.allows(job, target=name) or ctx.caller.allows(job, target=f"{name}:{symbol}")


def targets(ctx, names, symbols=None, *, mode=None):
    if not names or (symbols is not None and len(names) != 1):
        raise FlowError("invalid_request", "Specify symbols for exactly one dataset")
    result = []
    for name in dict.fromkeys(names):
        spec = CATALOG.get(name)
        if not spec or (mode == "live" and not spec.live) or (mode == "history" and spec.frequency == "spot"):
            raise FlowError("invalid_request", "Unknown dataset or unsupported operation")
        for symbol in dict.fromkeys(symbols or spec.symbols):
            if not valid_symbol(name, symbol):
                raise FlowError("invalid_request", "Invalid symbol")
            if not allowed(ctx, name, symbol):
                raise FlowError("not_found")
            result.append((name, symbol))
    return [Series(ctx.app.paths.resource / "market", name, symbol) for name, symbol in result]


async def downloads(ctx, names, symbols, *, mode, scheduled):
    selected = targets(ctx, names, symbols, mode=mode)
    sources = await providers(ctx, BaseMarket, names)
    for name, provider in sources.items():
        if not scheduled and not provider.enabled:
            raise FlowError("dataset_disabled", name)
    return [(sources[item.dataset], item) for item in selected if sources[item.dataset].enabled]
