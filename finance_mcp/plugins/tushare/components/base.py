"""Shared market archive and provider contract for a configured Tushare account."""

from abc import ABC, abstractmethod
from functools import cached_property
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field, StringConstraints
from reme.app import BaseComponent, FlowError, Settings

from ..data.store import Market

if TYPE_CHECKING:
    from pandas import DataFrame


Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Codes = Annotated[list[Code], Field(min_length=1)]


class TushareSettings(Settings):
    index_codes: dict[Literal["a_index", "global"], Codes] = Field(default_factory=dict)


class BaseTushare(BaseComponent, ABC):
    component_type = "tushare"

    settings_model = TushareSettings

    def __init__(self, *, store: Market | None = None, **kwargs):
        super().__init__(**kwargs)
        self._store = store

    @cached_property
    def index_codes(self) -> dict[str, tuple[str, ...]]:
        return {market: tuple(dict.fromkeys(codes)) for market, codes in self.settings.index_codes.items()}

    @cached_property
    def store(self) -> Market:
        """Account quotas and request observations stay with the provider."""
        if self._store is not None:
            return self._store
        if self.app is None:
            raise FlowError("invalid_config", "A standalone Tushare account requires store=Market(path)")
        return Market.from_resource(self.paths.resource)

    @property
    def configured(self) -> bool:
        return True

    @abstractmethod
    async def fetch(self, name, params, *, guard=None) -> "DataFrame":
        """Fetch one logical dataset, including all variants and pages."""

    @abstractmethod
    async def query(self, endpoint, params, fields=(), *, paginated=False, guard=None) -> "DataFrame":
        """Read one endpoint under the account's admission policy."""
