import math
from dataclasses import dataclass


@dataclass(frozen=True)
class BacktestConfig:
    top_ns: tuple[int, ...] = (1, 2, 3, 5, 10, 20, 30)
    holding_days: int | None = 1
    buy_cost_rate: float = 0.0005
    sell_cost_rate: float = 0.0015
    missing_market_as_suspension: bool = False


@dataclass(frozen=True)
class RankRetentionPolicy:
    replacement_fraction: float = 1.0
    minimum_holding_days: int = 1
    rank_buffer: float = 1.0

    def replacement_limit(self, n: int) -> int:
        return max(1, math.floor(n * self.replacement_fraction + 1e-12))

    def should_exit(self, *, rank: int | None, age: int, n: int) -> bool:
        return age >= self.minimum_holding_days and (rank is None or rank > math.ceil(n * self.rank_buffer))
