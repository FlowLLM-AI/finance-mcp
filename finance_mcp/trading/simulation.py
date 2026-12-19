"""Simulate frozen targets. The strategy supplies ranks, eligibility and exit policy."""

from ..utils.files import atomic
from .ledger import PortfolioLedger
from .models import BacktestConfig


def simulate(
    path, slot, prices, rankings, n, *, policy=None, events=None, holding_days=1, allow_missing=False
):
    days = sorted(prices)
    if not days or not set(rankings) <= set(days):
        raise ValueError("Unaligned ranking and market dates")
    cfg = BacktestConfig(top_ns=(n,), holding_days=holding_days, missing_market_as_suspension=allow_missing)
    account = PortfolioLedger(cfg, days, slot, policy=policy, events=events)
    ranks = {day: {r["ts_code"]: i + 1 for i, r in enumerate(rows)} for day, rows in rankings.items()}
    account.run(n, days, prices, rankings, ranks, set(rankings))
    if account.incomplete:
        raise ValueError("Missing quotes for open positions")
    atomic(path / "daily.json", account.daily)
    for name, frame in account.frames().items():
        frame.write_parquet(path / f"{name}.parquet")
    return account.daily[-1]["net_value"]
