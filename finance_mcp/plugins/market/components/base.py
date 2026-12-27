"""Configured price providers. Historical and live access are independent capabilities."""

from reme.app import BaseComponent

from ..resources.catalog import CATALOG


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

    @property
    def key(self) -> str:
        """The catalog key stays local even when the application qualifies a shared component name."""
        return self.name.rsplit(".", 1)[-1]

    async def _start(self):
        if self.key not in CATALOG or (self.datasets and self.key not in self.datasets):
            raise ValueError(f"Unsupported dataset {self.name} for {type(self).__name__}")
        spec = CATALOG[self.key]
        if spec.frequency != "spot" and type(self).history is BaseMarket.history:
            raise ValueError(f"Missing history support for {self.name}")
        if spec.live and type(self).realtime is BaseMarket.realtime:
            raise ValueError(f"Missing live support for {self.name}")
