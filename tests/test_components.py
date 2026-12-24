"""Exercise the application's provider contracts, including replacement via configuration."""

import sys
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from flowllm import register
from flowllm.core import Caller

from finance_mcp import FinanceMcpApp
from finance_mcp.components.market.base import BaseMarket
from finance_mcp.components.market.catalog import CATALOG
from finance_mcp.components.news.base import BaseNews
from finance_mcp.components.news.catalog import SOURCES
from finance_mcp.components.tushare.base import BaseTushare

__all__ = ["ReplayMarket", "ReplayNews", "ReplaySpot", "ReplayTushare"]


@register("replay")
class ReplayTushare(BaseTushare):
    async def fetch(self, name, params, *, guard=None):
        return await self.query(name, params, guard=guard)

    async def query(self, endpoint, params, fields=(), *, paginated=False, guard=None):
        return pd.DataFrame(
            [
                {
                    "ts_code": "600000.SH",
                    "trade_date": params["trade_date"],
                    "open": 8.0,
                    "high": 8.0,
                    "low": 8.0,
                    "close": 8.0,
                }
            ]
        )


@register("replay")
class ReplayNews(BaseNews):
    async def fetch(self, window):
        return [{"news_id": self.name, "published_at": window.end.isoformat()}]


@register("replay")
class ReplayMarket(BaseMarket):
    async def history(self, series, start, end, *, implicit):
        return [{"trade_date": start.date(), "close": Decimal("21")}]


@register("spot")
class ReplaySpot(BaseMarket):
    async def realtime(self, symbol):
        return {"price": Decimal("21"), "quoted_at": datetime(2025, 1, 1, tzinfo=UTC)}


class ReplayApp(FinanceMcpApp):
    modules = (*FinanceMcpApp.modules, sys.modules[__name__])


async def test_spot_backend_needs_only_live_access(tmp_path):
    components = {"market": {"metals_spot": {"backend": "spot"}}}
    async with ReplayApp(workspace={"root": str(tmp_path)}, components=components) as app:
        result = await app.call("market_realtime", dataset="metals_spot", symbols=["XAU"])
        assert result.success
        assert result.answer[0]["price"] == "21"


async def test_configured_backends_match_the_catalog(tmp_path):
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as app:
        for kind, catalog, base in (("news", SOURCES, BaseNews), ("market", CATALOG, BaseMarket)):
            assert set(app.graph.names(kind)) == set(catalog)
            for name in catalog:
                assert isinstance(await app.graph.get(kind, name), base)
        fed = await app.graph.get("news", "fed")
        ecb = await app.graph.get("news", "ecb")
        assert type(fed) is type(ecb)
        assert fed is not ecb
        assert "replay" not in app.registry.backends("tushare")


async def test_substitute_backends_without_changing_jobs(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    overrides = {
        "news": {"fed": {"backend": "replay"}, "ecb": {"backend": "replay"}},
        "market": {"wti_daily": {"backend": "replay"}},
        "tushare": {"default": {"backend": "replay"}},
    }
    async with ReplayApp(workspace={"root": str(tmp_path)}, components=overrides) as app:
        news = await app.call("news_download", sources=["fed", "ecb", "fed"])
        assert news.success
        assert [row["source"] for row in news.answer] == ["fed", "ecb"]
        market = await app.call(
            "market_download", datasets=["wti_daily"], start="2024-01-02", end="2024-01-03"
        )
        assert market.success
        assert market.answer[0]["latest"] == "2024-01-02"
        assert (await app.call("tushare_download", datasets=["daily"], day="20240102")).success
        result = await app.call("tushare_read", dataset="daily", partition="20240102")
        assert result.answer["rows"][0]["close"] == 8.0


async def test_reject_foreign_target_before_loading_first_backend(tmp_path, monkeypatch):
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, lazy_components=True) as app:
        resolve = AsyncMock(wraps=app.graph.get)
        monkeypatch.setattr(app.graph, "get", resolve)
        for job, key, names in (
            ("news_download", "sources", ["fed", "ecb"]),
            ("market_download", "datasets", ["binance_daily", "wti_daily"]),
        ):
            caller = Caller("desk", {job: {"targets": names[:1]}})
            result = await app.job_manager.call(job, {key: names}, caller)
            assert not result.success
            assert result.metadata["error"]["code"] == "not_found"
        resolve.assert_not_awaited()


@pytest.mark.parametrize(
    ("kind", "target", "backend"),
    [
        ("news", "fed", "calendar"),
        ("news", "hkma", "rss"),
        ("market", "binance_1min", "wti"),
        ("market", "wti_daily", "binance"),
    ],
)
async def test_incompatible_builtin_backend_fails_at_startup(tmp_path, kind, target, backend):
    components = {kind: {target: {"backend": backend}}}
    with pytest.raises(ValueError, match=target):
        async with FinanceMcpApp(workspace={"root": str(tmp_path)}, components=components):
            pytest.fail("An incompatible provider was accepted")
