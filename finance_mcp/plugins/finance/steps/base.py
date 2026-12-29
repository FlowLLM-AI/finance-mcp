"""Map domain storage errors at the job boundary."""

from abc import ABC, abstractmethod

from reme_app import BaseStep, FlowError

from finance_mcp.core.files import StorageError


class DataStep(BaseStep, ABC):
    async def execute(self, ctx):
        try:
            return await self.run(ctx)
        except StorageError as error:
            raise FlowError(error.code) from error

    @abstractmethod
    async def run(self, ctx) -> object:
        """Execute a collection or read with storage errors mapped at the boundary."""
