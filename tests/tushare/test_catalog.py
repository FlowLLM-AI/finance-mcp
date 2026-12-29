"""Component ownership, catalog definitions and configured Job access."""

import csv
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from reme_app import FlowError

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.plugins.finance.components.tushare import pro as tushare
from finance_mcp.plugins.finance.components.tushare.pro import TusharePro
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY, CATALOG
from finance_mcp.plugins.finance.resources.tushare.fields import DAILY_FIELDS

from .samples import CODE, DAY, page


async def test_component_isolation(client, tmp_path, monkeypatch):
    monkeypatch.setattr(tushare, "time", SimpleNamespace(time=lambda: 100.0))
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(["ts_code"], [CODE])))
    monkeypatch.setenv("TUSHARE_RPM", "60")
    async with FinanceMcpApp(workspace={"root": str(tmp_path / "other")}) as other:
        second = await other.component("tushare")
        assert second.store.root != client.store.root
        await client.query("daily", {})
        await client.query("rt_k", {})
        await second.query("daily", {})
        assert client._claim("test", "daily", 1) == 0
        assert client._claim("test", "daily", 1) == 1
        assert second._claim("test", "daily", 1) == 0


async def test_standalone_and_managed_tushare_keep_separate_quota_and_partitions(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")

    async def request(*args, before_attempt, **kwargs):
        await before_attempt()
        return page(DAILY_FIELDS, [CODE, DAY, *range(len(DAILY_FIELDS) - 2)])

    monkeypatch.setattr(tushare, "request", request)
    async with TusharePro() as unbound:
        with pytest.raises(FlowError, match="store=Market"):
            await unbound.query("daily", {})

    account = Market(tmp_path / "account")
    async with TusharePro(store=account) as provider:
        await provider.query("daily", {})
        query = {"dataset": "daily", "partition": DAY}
        workspace = {"root": str(tmp_path / "first"), "resource_dir": "feeds"}
        async with FinanceMcpApp(workspace=workspace) as first:
            assert (await first.call("tushare_download", datasets=["daily"], day=DAY)).success
            assert (await first.call("tushare_read", **query)).success
            assert (await first.call("tushare_coverage", **query)).answer["complete"]
        async with FinanceMcpApp(workspace={"root": str(tmp_path / "second")}) as second:
            result = await second.call("tushare_read", **query)
            assert result.metadata["error"]["code"] == "not_found"
        assert provider.app is None
        assert provider.is_started
    archive = tmp_path / "first/feeds/tushare"
    assert Market(archive).info("daily", DAY)
    assert account.info("daily", DAY) is None
    assert (account.root / ".quota").is_dir()
    assert (archive / ".quota").is_dir()
    assert not (tmp_path / "resource").exists()


async def test_catalog_and_permissions(app, monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(tushare, "request", provider)
    assert not app.registry.backends("task")
    assert API_REGISTRY.keys() <= CATALOG.keys()
    assert all(name not in CATALOG for name in ["p_save", "p_delete", "pro_bar"])
    for req in [
        {"datasets": ["daily"], "days": True},
        {"datasets": ["daily", "../x"]},
        {"datasets": ["daily", "pro_bar"]},
        {"datasets": ["daily"], "params": {"token": "secret"}},
        {"datasets": ["rt_k"]},
    ]:
        assert not (await app.call("tushare_download", **req)).success
    for args in ({"allow_conflicts": 1}, {"offset": False}, {"limit": 1.0}):
        result = await app.call("tushare_read", dataset="daily", **args)
        assert result.metadata["error"]["code"] == "invalid_request"
    provider.assert_not_called()


async def test_catalog_matches_request_dates_and_endpoints(app, client, monkeypatch):
    catalog = (await app.call("tushare_catalog")).answer
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    for name in ("index_daily", "index_dailybasic", "index_global"):
        assert "date" not in catalog[name]
        await app.call("tushare_download", datasets=[name], day=DAY)
        assert "trade_date" not in provider.call_args.args[1]
    assert catalog["fina_indicator_vip"]["date"] == "ann_date"
    await app.call("tushare_download", datasets=["fina_indicator_vip"], day=DAY)
    provider.assert_awaited()
    assert provider.call_args.args[1] == {"ann_date": DAY}
    assert catalog["etf_auction"]["endpoint"] == "stk_auction"
    assert catalog["stk_mins_1min"]["endpoint"] == "stk_mins"


def test_catalog_and_csv_agree_on_automatic_pagination():
    with (Path(__file__).parents[2] / "docs/data/tushare.csv").open(encoding="utf-8") as stream:
        listed = {row["API"] for row in csv.DictReader(stream) if row["当前自动分页"] == "是"}
    assert listed == {name for name, meta in CATALOG.items() if meta.get("pages")}
    assert len(listed) == 25
    assert listed - API_REGISTRY.keys() == {"fund_manager"}
    for name in listed:
        assert not {"offset", "limit"}.intersection(CATALOG[name]["params"])


def test_tushare_plugin_with_operations():
    settings = FinanceMcpApp.plan(
        {"schedules": {"tushare_live_cron": {"enabled": False}}},
        managed=True,
    ).config
    assert {"tushare_download", "manage_service", "news_read"} <= settings.jobs.keys()
    assert not settings.jobs["tushare_download"].expose
    assert settings.jobs["tushare_daily_cron"].enabled
    assert settings.jobs["tushare_daily_cron"].steps
    assert not settings.schedules["tushare_live_cron"].enabled


async def test_custom_resource_dir(tmp_path, monkeypatch):
    provider = AsyncMock(
        return_value=pd.DataFrame({"ts_code": [CODE], "trade_date": [DAY], "adj_factor": [1.1]})
    )
    async with FinanceMcpApp(workspace={"root": str(tmp_path), "resource_dir": "data/feeds"}) as service:
        client = await service.component("tushare")
        monkeypatch.setattr(client, "query", provider)
        result = await service.call("tushare_download", datasets=["adj_factor"], day=DAY)
        assert result.success, result
        assert (tmp_path / "data/feeds/tushare/a_stock/2024" / DAY / "adj_factor.parquet").is_file()
        assert not (tmp_path / "resource").exists()
        assert not (tmp_path / "tushare").exists()


async def test_all_catalog_routes(app, client, monkeypatch):
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    assert len(CATALOG) == 286
    for name, meta in CATALOG.items():
        spec = API_REGISTRY.get(name)
        assert meta["params"]
        assert not meta.get("date") or meta["date"] in meta["params"]
        assert "token" not in meta["params"]
        if spec:
            assert (spec.mode == "realtime") == meta["live"]
            continue
        job = "tushare_realtime" if meta["live"] else "tushare_download"
        response = await app.call(job, datasets=[name])
        assert response.success, (name, response)
        assert provider.call_args.args[0] == name


@pytest.mark.parametrize(("api", "code"), [("rt_k", CODE), ("rt_etf_k", "510300.SH")])
async def test_snapshot_is_available_on_demand(app, client, monkeypatch, api, code):
    provider = AsyncMock(return_value=pd.DataFrame([{"ts_code": code, "open": 10}]))
    monkeypatch.setattr(client, "fetch", provider)
    result = await app.call("tushare_realtime", datasets=[api], params={"ts_code": code})
    assert result.success
    provider.assert_awaited_once_with(api, {"ts_code": code})
    assert client.store.file(api, result.answer[0]["day"]).parent.name == api
