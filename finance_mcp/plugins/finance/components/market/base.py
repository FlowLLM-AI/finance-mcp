"""Configured price providers. Historical and live access are independent capabilities."""

from reme_app import BaseComponent

from finance_mcp.plugins.finance.resources.market.catalog import CATALOG


class BaseMarket(BaseComponent):
    component_type = "market"
    datasets: tuple[str, ...] = ()

    @property
    def enabled(self) -> bool:
        return True

    async def history(self, series, start, end, *, implicit) -> list[dict]:
        raise ValueError(f"{self.name} does not support historical prices")

    async def realtime(self, symbol) -> dict:
        raise ValueError(f"{self.name} does not support live quotes")

    async def _start(self):
        if self.name not in CATALOG or (self.datasets and self.name not in self.datasets):
            raise ValueError(f"Unsupported dataset {self.name} for {type(self).__name__}")
        spec = CATALOG[self.name]
        if spec.frequency != "spot" and type(self).history is BaseMarket.history:
            raise ValueError(f"Missing history support for {self.name}")
        if spec.live and type(self).realtime is BaseMarket.realtime:
            raise ValueError(f"Missing live support for {self.name}")
