"""Rolling sources share the same source-to-parser mapping as embedded clients."""

from types import ModuleType

from reme.app import register

from ...providers import calendar, hkma, rolling, rss
from ..base import BaseNews


class RollingNews(BaseNews):
    provider: ModuleType

    async def _start(self):
        if rolling.provider(self.key) is not self.provider:
            raise ValueError(f"Unsupported source {self.name} for {type(self).__name__}")

    async def fetch(self, window):
        return await rolling.download(self.key, reader=self.provider)


@register("rss")
class RssNews(RollingNews):
    provider = rss


@register("hkma")
class HkmaNews(RollingNews):
    provider = hkma


@register("calendar")
class CalendarNews(RollingNews):
    provider = calendar
