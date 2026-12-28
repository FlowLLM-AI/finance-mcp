"""Exercise the application's provider contracts, including replacement via configuration."""

import sys
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from reme.app import register

from finance_mcp import FinanceMcpApp
from finance_mcp.plugins.market.components.base import BaseMarket
from finance_mcp.plugins.market.resources.catalog import CATALOG
from finance_mcp.plugins.news.components.base import BaseNews
from finance_mcp.plugins.news.resources.catalog import SOURCES
from finance_mcp.plugins.tushare.components.base import BaseTushare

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
    backends = (sys.modules[__name__],)


async def test_spot_backend_needs_only_live_access(tmp_path):
    components = {"market": {"finance-market.metals_spot": {"backend": "spot"}}}
    async with ReplayApp(workspace={"root": str(tmp_path)}, components=components) as app:
        result = await app.call("market_realtime", dataset="metals_spot", symbols=["XAU"])
        assert result.success
        assert result.answer[0]["price"] == "21"


async def test_configured_backends_match_the_catalog(tmp_path):
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as app:
        for kind, catalog, base in (("news", SOURCES, BaseNews), ("market", CATALOG, BaseMarket)):
            assert set(app.component_names(kind)) == set(catalog)
            for name in catalog:
                assert isinstance(await app.component(kind, name), base)
        fed = await app.component("news", "fed")
        ecb = await app.component("news", "ecb")
        assert type(fed) is type(ecb)
        assert fed is not ecb
        assert "replay" not in app.registry.backends("tushare")


async def test_substitute_backends_without_changing_jobs(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    overrides = {
        "news": {"finance-news.fed": {"backend": "replay"}, "finance-news.ecb": {"backend": "replay"}},
        "market": {"finance-market.wti_daily": {"backend": "replay"}},
        "tushare": {"finance-tushare.default": {"backend": "replay"}},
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


@pytest.mark.parametrize(
    ("kind", "key", "names"),
    [("news", "sources", ["fed", "ecb"]), ("market", "datasets", ["binance_daily", "wti_daily"])],
)
async def test_reject_unbound_target_before_fetching_any_data(tmp_path, monkeypatch, kind, key, names):
    job = kind + "_download"
    step = {"backend": job, "refs": {"providers": names[:1]}}
    async with FinanceMcpApp(
        workspace={"root": str(tmp_path)}, jobs={f"finance-{kind}.{job}": {"steps": [step]}}
    ) as app:
        provider = await app.component(kind, names[0])
        fetch = AsyncMock()
        monkeypatch.setattr(provider, "fetch" if kind == "news" else "history", fetch)
        result = await app.call(job, **{key: names})
        assert not result.success
        assert result.metadata["error"]["code"] == "not_found"
        fetch.assert_not_awaited()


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
    components = {kind: {f"finance-{kind}.{target}": {"backend": backend}}}
    with pytest.raises(ValueError, match=target):
        async with FinanceMcpApp(workspace={"root": str(tmp_path)}, components=components):
            pytest.fail("An incompatible provider was accepted")


async def test_catalog_keys_survive_component_name_collisions(tmp_path, monkeypatch):
    monkeypatch.delenv("GOLD_API_KEY", raising=False)
    monkeypatch.setenv("FINANCE_METALS_ENABLED", "1")
    # App and plugin components share names. Only their graph identities are qualified.
    components = {
        "news": {"fed": {"backend": "finance-news.rss"}, "cls": {"backend": "finance-news.cls"}},
        "market": {"metals_spot": {"backend": "finance-market.metals"}},
    }
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}, components=components) as app:
        assert (await app.call("news_catalog")).answer.keys() == SOURCES.keys()
        assert (await app.call("market_catalog")).answer["metals_spot"]["enabled"]
        assert (await app.call("market_read", dataset="metals_spot", symbol="XAU")).success
        provider = await app.component("news", "finance-news.fed")
        monkeypatch.setattr(provider, "fetch", AsyncMock(return_value=[]))
        assert (await app.call("news_download", sources=["fed"])).success
        provider.fetch.assert_awaited_once()


async def test_do_not_silently_shadow_two_bound_providers(tmp_path):
    step = {"backend": "news_download", "refs": {"providers": ["finance-news.fed", "app.fed"]}}
    async with ReplayApp(
        workspace={"root": str(tmp_path)},
        components={"news": {"fed": {"backend": "replay"}, "finance-news.fed": {"backend": "replay"}}},
        jobs={"finance-news.news_download": {"steps": [step]}},
    ) as app:
        result = await app.call("news_download", sources=["fed"])
        assert result.metadata["error"]["code"] == "invalid_config"


async def test_provider_uses_workspace_and_its_own_settings(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    workspace = {"root": "data", "resource_dir": "feeds"}
    settings = {"index_codes": {"a_index": ["000300.SH"]}}
    components = {"tushare": {"finance-tushare.default": {"settings": settings}}}
    async with FinanceMcpApp(launch=tmp_path, workspace=workspace, components=components) as app:
        client = await app.component("tushare")
        assert client.store.root == tmp_path / "data/feeds/tushare"
        assert client.index_codes["a_index"] == ("000300.SH",)
