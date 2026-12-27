"""Continuous and historical CLS news."""

from reme.app import register

from ..base import BaseNews
from ..providers import cls


@register("cls")
class ClsNews(BaseNews):
    supports_history = True

    async def fetch(self, window):
        if window.start is not None:
            return await cls.download(window.start, window.end)
        return await cls.download(end=window.end, recent=window.recent)
