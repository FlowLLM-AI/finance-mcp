"""Shared market archive and provider contract for a configured Tushare account."""

from abc import ABC, abstractmethod
from functools import cached_property
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field, StringConstraints
from reme.app import BaseComponent, FlowError, Settings

from .store import Market

if TYPE_CHECKING:
    from pandas import DataFrame


Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Codes = Annotated[list[Code], Field(min_length=1)]


class TushareSettings(Settings):
    index_codes: dict[Literal["a_index", "global"], Codes] = Field(default_factory=dict)


class BaseTushare(BaseComponent, ABC):
    component_type = "tushare"

    settings_model = TushareSettings

    @cached_property
    def index_codes(self) -> dict[str, tuple[str, ...]]:
        return {market: tuple(dict.fromkeys(codes)) for market, codes in self.settings.index_codes.items()}

    @cached_property
    def store(self) -> Market:
        if self.app is None:
            raise FlowError("not_started")
        path = self.app.paths.resource / "tushare"
        if path.resolve() != path:
            raise FlowError("invalid_path")
        return Market(path)

    @property
    def configured(self) -> bool:
        return True

    @abstractmethod
    async def fetch(self, name, params, *, guard=None) -> "DataFrame":
        """Fetch one logical dataset, including all variants and pages."""

    @abstractmethod
    async def query(self, endpoint, params, fields=(), *, paginated=False, guard=None) -> "DataFrame":
        """Read one endpoint under the account's admission policy."""
