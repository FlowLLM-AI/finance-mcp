"""Resolve permitted market targets and closed time ranges."""

import os
import re
from datetime import datetime, time

from flowllm import FlowError

from ...components.market import binance
from ...components.market.catalog import CATALOG
from ...components.market.store import Series, as_day
from ...utils.dates import DAY, MINUTE


def enabled(name):
    if not name.startswith("metals_"):
        return True
    return os.getenv("FINANCE_METALS_ENABLED", "1") == "1" and (
        name == "metals_spot" or bool(os.getenv("GOLD_API_KEY"))
    )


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
            if not re.fullmatch(binance.SYMBOL_PATTERN, symbol) or (
                not name.startswith("binance_") and symbol not in spec.symbols
            ):
                raise FlowError("invalid_request", "Invalid symbol")
            if not allowed(ctx, name, symbol):
                raise FlowError("not_found")
            if mode and not enabled(name):
                raise FlowError("dataset_disabled", name)
            result.append((name, symbol))
    return [Series(ctx.app.paths.resource / "market", name, symbol) for name, symbol in result]


def bounds(series, req, now, latest, *, download):
    now = now.astimezone(series.zone)
    today = datetime.combine(now.date(), time.min, series.zone)
    stop = today if series.daily else now.replace(second=0, microsecond=0) if series.minute else now
    if req.start:
        start = datetime.combine(req.start, time.min, series.zone)
        end = datetime.combine(req.end, time.min, series.zone)
        return start, min(end, stop)
    if req.days:
        return stop - req.days * DAY, stop
    if not download:
        start = datetime.combine(as_day(latest), time.min, series.zone) if latest else today
        return start, min(start + DAY, stop)
    if series.minute:
        return (latest - 4 * MINUTE if latest else stop - DAY), stop
    start = today - 7 * DAY
    if latest:
        start = min(start, datetime.combine(as_day(latest), time.min, series.zone) - 6 * DAY)
    return start, stop
