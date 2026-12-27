"""Continuous and historical CLS news."""

from reme.app import register

from ...providers import cls
from ..base import BaseNews


@register("cls")
class ClsNews(BaseNews):
    supports_history = True

    async def fetch(self, window):
        if window.start is not None:
            return await cls.download(window.start, window.end)
        return await cls.download(end=window.end, recent=window.recent)
