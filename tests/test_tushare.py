"""Test local publication and real Job dispatch without a provider account."""

from datetime import datetime
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from flowllm.services import Access

from finance_mcp import FinanceMcpApp
from finance_mcp.results import Publication
from finance_mcp.tushare import Market, client
from finance_mcp.tushare.api import API_REGISTRY
from finance_mcp.tushare.collect import CATALOG, SHANGHAI, grid, minute_gaps
from finance_mcp.tushare.fields import DAILY_FIELDS
from finance_mcp.tushare.live import capture
from finance_mcp.utils.files import read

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
    pinned = Market(tmp_path / "tushare").snapshot(["daily"])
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
    assert Market(tmp_path / "tushare").info("namechange") is None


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


async def test_live_window(tmp_path, monkeypatch):
    store = Market(tmp_path)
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


def test_group_publication(tmp_path):
    def publish(day, slot):
        pub = Publication(tmp_path, "backtest", "annual", slot, day)
        return pub.publish(pools=["all"], emas=[40], tops=[5], group=("1445", "1500"))

    index = tmp_path / "published/catalog.json"
    assert publish(DAY, "1445")["pending"] == ["1500"]
    assert not index.exists()
    publish(DAY, "1500")
    assert len(read(index, [])) == 2
    publish("20240102", "1445")
    publish("20240102", "1500")
    assert read(index, [])[0]["day"] == DAY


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
        assert Market(tmp_path / "tushare").info("stk_limit", DAY)


def test_shared_ledger(tmp_path):
    import polars as pl

    from finance_mcp.trading.simulation import simulate

    days = [DAY, "20240104", "20240105"]
    prices = {
        d: pl.DataFrame(
            {
                "ts_code": [CODE],
                "price": [10.0],
                "adjustment_factor": [1.0],
                "market_status": ["quoted"],
                "can_buy": [True],
                "can_sell": [d != days[1]],
            }
        )
        for d in days
    }
    final = simulate(tmp_path, "1445", prices, {DAY: [{"ts_code": CODE}]}, 1)
    assert final == pytest.approx((1 - 0.0015) / (1 + 0.0005))
    rows = read(tmp_path / "daily.json", [])
    assert [r["count"] for r in rows] == [1, 1, 0]


async def test_minute_retry_reuses_only_complete_batches(app, tmp_path, monkeypatch):
    store = Market(tmp_path / "tushare")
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
