"""Test local publication and real Job dispatch without a provider account."""

from datetime import datetime
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from flowllm.services import Access

from finance_mcp import FinanceMcpApp
from finance_mcp.tushare import Market, client
from finance_mcp.tushare.api import API_REGISTRY
from finance_mcp.tushare.collect import CATALOG, SHANGHAI, grid, minute_gaps
from finance_mcp.tushare.fields import DAILY_FIELDS
from finance_mcp.tushare.live import capture

DAY = "20240103"
CODE = "600000.SH"


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOWLLM_TOKEN", raising=False)
    monkeypatch.setenv("TUSHARE_TOKEN", "synthetic")
    monkeypatch.setenv("TUSHARE_RPM", "60000")
    async with FinanceMcpApp(workspace_dir=str(tmp_path)) as instance:
        yield instance


def page(fields, row, more=False):
    return {"code": 0, "data": {"fields": list(fields), "items": [row], "has_more": more}}


async def test_catalog_and_permissions(app, monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(client, "request", provider)
    assert not app.registry.backends("task")
    public = app.job_manager.public(Access(app).authenticate({}, "http"))
    assert "tushare_catalog" in public
    assert not {"tushare_download", "tushare_read", "tushare_realtime", "tushare_coverage"} & public.keys()
    assert API_REGISTRY.keys() <= CATALOG.keys()
    assert all(name not in CATALOG for name in ["p_save", "p_delete"])
    for req in [
        {"datasets": ["daily", "../x"]},
        {"datasets": ["daily"], "params": {"token": "secret"}},
        {"datasets": ["rt_k"]},
    ]:
        assert not (await app.call("tushare_download", **req)).success
    provider.assert_not_called()


async def test_download_and_pin(app, monkeypatch, tmp_path):
    row = [CODE, DAY, *range(len(DAILY_FIELDS) - 2)]
    provider = AsyncMock(return_value=page(DAILY_FIELDS, row))
    monkeypatch.setattr(client, "request", provider)

    async def collect():
        response = await app.call("tushare_download", datasets=["daily"], day=DAY)
        assert response.success, response
        return response.answer[0]

    assert (await collect())["changed"]
    assert not (await collect())["changed"]
    pinned = Market(tmp_path / "resource/tushare").snapshot(["daily"])
    provider.return_value = page(DAILY_FIELDS, [*row[:2], 999, *row[3:]])
    assert (await collect())["changed"]
    assert pinned.table("daily", DAY)["open"][0] == 0
    args = {"dataset": "daily", "partition": DAY}
    assert (await app.call("tushare_read", **args, columns=["open"])).answer["rows"] == [{"open": 999}]
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    pinned.path("daily", DAY).write_bytes(b"broken")
    with pytest.raises(ValueError, match="Corrupt"):
        pinned.path("daily", DAY)


async def test_short_page_and_permission_failure(app, monkeypatch, tmp_path):
    fields = ["ts_code", "start_date", "ann_date", "end_date", "name", "change_reason"]
    first = page(fields, [CODE, DAY, DAY, None, "test", "rename"], True)
    provider = AsyncMock(side_effect=[first, {"code": -2001}])
    monkeypatch.setattr(client, "request", provider)
    response = await app.call("tushare_download", datasets=["namechange"], day=DAY)
    assert not response.success
    assert response.metadata["failures"][0]["dataset"] == "namechange"
    assert provider.call_args.kwargs["json"]["params"]["offset"] == 1
    assert Market(tmp_path / "resource/tushare").info("namechange") is None


@pytest.mark.parametrize(("freq", "size"), [("1min", 241), ("15min", 17)])
def test_exact_grid(freq, size):
    points = sorted(grid(DAY, freq))
    assert len(points) == size
    frame = pd.DataFrame(
        {
            "ts_code": CODE,
            "freq": freq,
            "trade_time": points,
            "open": 1,
            "high": 1,
            "low": 1,
            "close": 1,
            "vol": 0,
            "amount": 0,
        }
    )
    assert not minute_gaps(frame, DAY, freq, [CODE])
    frame.loc[1, "trade_time"] = points[0]
    assert minute_gaps(frame, DAY, freq, [CODE]) == [CODE]


async def test_live_window(app, tmp_path, monkeypatch):
    store = Market(tmp_path / "resource/tushare")
    store.publish(
        "stock_basic", "static", pd.DataFrame({"ts_code": [CODE, "800000.BJ"], "list_status": ["L", "L"]})
    )
    row = {"ts_code": CODE, "trade_time": "2024-01-03 09:45:00", "close": 11.0, "amount": 100.0, "vol": 10.0}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    now = datetime(2024, 1, 3, 9, 46, tzinfo=SHANGHAI)
    assert (await capture(store, now))[0]["dataset"] == "rt_0945"
    assert not await capture(store, now)
    provider.assert_awaited_once()
    args = {"dataset": "rt_0945", "partition": DAY}
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).answer["rows"][0]["ts_code"] == CODE
    assert not (await app.call("tushare_read", dataset="rt_1200", partition=DAY)).success
    assert not (await app.call("tushare_realtime", datasets=["rt_0945"])).success


async def test_scheduled_step(tmp_path, monkeypatch):
    provider = AsyncMock(
        return_value=pd.DataFrame(
            {"ts_code": [CODE], "trade_date": [DAY], "down_limit": [9.0], "up_limit": [11.0]}
        )
    )
    monkeypatch.setattr(client, "query", provider)
    config = {
        "tushare_open_cron": {
            "enabled": True,
            "cron_steps": [{"backend": "tushare_download", "batch": {"datasets": ["stk_limit"], "day": DAY}}],
        }
    }
    async with FinanceMcpApp(workspace_dir=str(tmp_path), jobs=config) as service:
        manager = service.job_manager
        result = await manager.scheduled(manager.jobs["tushare_open_cron"], "scheduled")
        assert result.success, result
        assert Market(tmp_path / "resource/tushare").info("stk_limit", DAY)


async def test_minute_retry_reuses_only_complete_batches(app, tmp_path, monkeypatch):
    store = Market(tmp_path / "resource/tushare")
    codes = [f"{600000 + i}.SH" for i in range(25)]
    store.publish("daily", DAY, pd.DataFrame({"ts_code": [*codes, "800001.BJ"]}))
    points = sorted(grid(DAY, "1min"))
    calls = []

    async def download(endpoint, params, fields):
        symbols = params["ts_code"].split(",")
        calls.append(symbols)
        if len(calls) == 2:
            raise ValueError("Interrupted")
        return pd.DataFrame(
            [
                {
                    "ts_code": c,
                    "trade_time": t,
                    "open": 1.0,
                    "high": 1.0,
                    "low": 1.0,
                    "close": 1.0,
                    "vol": 1.0,
                    "amount": 1.0,
                }
                for c in symbols
                for t in points
            ]
        )

    monkeypatch.setattr(client, "query", download)
    params = {"datasets": ["stk_mins_1min"], "day": DAY}
    assert not (await app.call("tushare_download", **params)).success
    assert store.info("stk_mins_1min", DAY) is None
    result = await app.call("tushare_download", **params)
    assert result.success, result
    assert list(map(len, calls)) == [24, 1, 1]
    assert result.answer[0]["rows"] == 25 * 241


async def test_custom_resource_dir(tmp_path, monkeypatch):
    provider = AsyncMock(
        return_value=pd.DataFrame({"ts_code": [CODE], "trade_date": [DAY], "adj_factor": [1.1]})
    )
    monkeypatch.setattr(client, "query", provider)
    async with FinanceMcpApp(workspace_dir=str(tmp_path), resource_dir="data/feeds") as service:
        result = await service.call("tushare_download", datasets=["adj_factor"], day=DAY)
        assert result.success, result
        assert (tmp_path / "data/feeds/tushare/adj_factor" / DAY / "latest.json").is_file()
        assert not (tmp_path / "resource").exists()
        assert not (tmp_path / "tushare").exists()


async def test_all_catalog_routes(app, monkeypatch):
    provider = AsyncMock(return_value=pd.DataFrame())
    monkeypatch.setattr(client, "query", provider)
    assert len(CATALOG) == 287
    for name, meta in CATALOG.items():
        spec = API_REGISTRY.get(name)
        assert meta["params"]
        assert "token" not in meta["params"]
        if spec:
            assert not spec.date_param or spec.date_param in meta["params"]
            continue
        job = "tushare_realtime" if meta["live"] else "tushare_download"
        response = await app.call(job, datasets=[name])
        assert response.success, (name, response)
        assert provider.call_args.args[0] == name


async def test_malformed_page(app, monkeypatch):
    monkeypatch.setattr(client, "request", AsyncMock(return_value={"code": 0, "data": None}))
    result = await app.call("tushare_download", datasets=["daily"], day=DAY)
    assert not result.success
    assert "Malformed" in result.metadata["failures"][0]["error"]


@pytest.mark.parametrize("etf", [False, True])
async def test_opening_snapshot_requires_timestamp(tmp_path, monkeypatch, etf):
    store = Market(tmp_path)
    code = "510300.SH" if etf else CODE
    store.publish(
        "etf_basic" if etf else "stock_basic",
        "static",
        pd.DataFrame({"ts_code": [code], "list_status": ["L"]}),
    )
    now = datetime(2024, 1, 3, 9, 31, tzinfo=SHANGHAI)
    row = {"ts_code": code, "open": 10, "pre_close": 9, "trade_time": "2024-01-02 15:00:00"}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    with pytest.raises(ValueError, match="coverage"):
        await capture(store, now, etf=etf)
    provider.return_value = pd.DataFrame([{**row, "trade_time": "2024-01-03 09:30:04"}])
    result = await capture(store, now, etf=etf)
    assert result[0]["dataset"] == ("rt_etf_0930" if etf else "rt_0930")
    assert "trade_time" in provider.call_args.args[2]


async def test_custom_minutes_leave_full_day_untouched(app, tmp_path, monkeypatch):
    row = {"ts_code": CODE, "trade_time": "2024-01-03 09:35:00", "close": 10.0}
    provider = AsyncMock(return_value=pd.DataFrame([row]))
    monkeypatch.setattr(client, "query", provider)
    result = await app.call(
        "tushare_download", datasets=["stk_mins"], day=DAY, params={"ts_code": CODE, "freq": "5min"}
    )
    assert result.success, result
    assert result.answer[0]["day"].startswith(DAY + "-")
    assert Market(tmp_path / "resource/tushare").info("stk_mins", DAY) is None
    assert provider.call_args.args[1]["freq"] == "5min"
