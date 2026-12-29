"""Validate response pages and reject incomplete or inconsistent boundaries."""

from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.plugins.finance.components.tushare import pro as tushare
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

from .samples import CODE, DAY, page


async def test_short_page_and_permission_failure(app, monkeypatch, tmp_path):
    fields = ["ts_code", "start_date", "ann_date", "end_date", "name", "change_reason"]
    first = page(fields, [CODE, DAY, DAY, None, "test", "rename"], True)
    provider = AsyncMock(side_effect=[first, {"code": -2001}])
    monkeypatch.setattr(tushare, "request", provider)
    response = await app.call("tushare_download", datasets=["namechange"], day=DAY)
    assert not response.success
    assert response.metadata["failures"][0]["dataset"] == "namechange"
    assert provider.call_args.kwargs["json"]["params"] == {"offset": 0, "limit": 1800}
    assert Market(tmp_path / "resource/tushare").info("namechange") is None


def namechange_page(rows, *, more=False):
    items = [[code, day, DAY, None, "test", "rename"] for code, day in rows]
    return {
        "code": 0,
        "data": {"fields": list(API_REGISTRY["namechange"].sort_fields), "items": items, "has_more": more},
    }


async def test_namechange_keeps_whole_dates_when_ties_move(app, client, monkeypatch):
    # The first page ends inside a large date. The provider reorders its rows on every request.
    latest = [("A", "20240104")]
    group = [(str(i), DAY) for i in range(1289)]
    older = [(str(i), "20240102") for i in range(600)]
    provider = AsyncMock(
        side_effect=[
            namechange_page(latest + group[:899], more=True),
            namechange_page(group[-900:], more=True),
            namechange_page(group[::-1] + older[:511], more=True),
            namechange_page(older[::-1]),
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    response = await app.call("tushare_download", datasets=["namechange"])
    assert response.success
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"offset": 0, "limit": 900},
        {"offset": 1, "limit": 900},
        {"offset": 1, "limit": 1800},
        {"offset": 1290, "limit": 900},
    ]
    saved = pd.read_parquet(client.store.file("namechange"))
    assert sorted(saved[["ts_code", "start_date"]].itertuples(index=False, name=None)) == sorted(
        latest + group + older
    )


@pytest.mark.parametrize(
    "second",
    [
        [],
        [("B", "20240101")],
        [("C", "20240102")],
        [("B", "20240102"), ("C", DAY)],
        [("C", "20240102"), ("C", "20240102")],
        [("B", "20240102"), ("C", "20230229")],
    ],
)
async def test_bad_namechange_boundary_preserves_current_version(app, client, monkeypatch, second):
    provider = AsyncMock(
        side_effect=[
            namechange_page([("old", DAY)]),
            namechange_page([("A", DAY), ("B", "20240102")], more=True),
            namechange_page(second),
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    assert (await app.call("tushare_download", datasets=["namechange"])).success
    before = client.store.info("namechange")
    assert not (await app.call("tushare_download", datasets=["namechange"])).success
    assert client.store.info("namechange") == before
    assert (await app.call("tushare_coverage", dataset="namechange")).answer["complete"]


async def test_namechange_limits_growth_and_preserves_filters(client, monkeypatch):
    provider = AsyncMock(return_value=namechange_page([(CODE, DAY)], more=True))
    monkeypatch.setattr(tushare, "request", provider)
    with pytest.raises(ValueError, match="complete namechange date"):
        await client.fetch("namechange", {"ts_code": CODE})
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"ts_code": CODE, "offset": 0, "limit": size} for size in (900, 1800, 3600)
    ]


@pytest.mark.parametrize("name", ["bak_daily", "fund_adj", "fund_manager"])
async def test_pagination_verifies_boundary_and_keeps_filters(client, monkeypatch, name):
    fields = ["ts_code", "trade_date", "adj_factor", "discount_rate"]
    rows = [[str(i), DAY, 1, None] for i in range(1001)]
    first = {"code": 0, "data": {"fields": fields, "items": rows[:1000]}}
    last = {"code": 0, "data": {"fields": fields, "items": rows[999:]}}
    provider = AsyncMock(side_effect=[first, last])
    monkeypatch.setattr(tushare, "request", provider)
    params = {"ann_date" if name == "fund_manager" else "trade_date": DAY}
    frame = await client.fetch(name, params)
    assert frame.ts_code.tolist() == [row[0] for row in rows]
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        dict(params, offset=0, limit=1000),
        dict(params, offset=999, limit=1000),
    ]


@pytest.mark.parametrize("second", [[], [["B"]], [["C"]], [["A"], ["B"]], [["B", "extra"]]])
async def test_incomplete_pages_do_not_replace_a_partition(app, client, monkeypatch, second):
    first = {"fields": ["ts_code"], "items": [["A"], ["B"]], "has_more": True}
    provider = AsyncMock(
        side_effect=[
            page(["ts_code", "trade_date"], [CODE, DAY]),
            {"code": 0, "data": first},
            {"code": 0, "data": dict(first, items=second, has_more=False)},
        ]
    )
    monkeypatch.setattr(tushare, "request", provider)
    args = {"datasets": ["bak_daily"], "day": DAY}
    assert (await app.call("tushare_download", **args)).success
    before = client.store.info("bak_daily", DAY)
    result = await app.call("tushare_download", **args)
    assert not result.success
    assert "page" in result.metadata["failures"][0]["error"]
    assert client.store.info("bak_daily", DAY) == before


async def test_one_row_page_still_advances(client, monkeypatch):
    provider = AsyncMock(side_effect=[page(["ts_code"], ["A"], True), page(["ts_code"], ["B"])])
    monkeypatch.setattr(tushare, "request", provider)
    frame = await client.query("us_daily", {}, paginated=True)
    assert frame.ts_code.tolist() == ["A", "B"]
    assert provider.call_args.kwargs["json"]["params"] == {"offset": 1, "limit": 1000}


async def test_cyclic_pages_stop_even_when_each_boundary_matches(client, monkeypatch):
    first = {"fields": ["ts_code"], "items": [["A"], ["B"]], "has_more": True}
    second = dict(first, items=[["B"], ["A"]])
    provider = AsyncMock(side_effect=[{"code": 0, "data": data} for data in (first, second, first)])
    monkeypatch.setattr(tushare, "request", provider)
    with pytest.raises(ValueError, match="Repeated page"):
        await client.query("us_daily", {}, paginated=True)
    assert provider.await_count == 3


@pytest.mark.parametrize("row", [[CODE], [CODE, DAY]])
async def test_malformed_single_page_never_publishes(app, client, monkeypatch, row):
    fields = ["ts_code", "trade_date" if len(row) == 1 else "ts_code"]
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=page(fields, row)))
    result = await app.call("tushare_download", datasets=["daily_basic"], day=DAY)
    assert not result.success
    assert "Malformed Tushare page" in result.metadata["failures"][0]["error"]
    assert client.store.info("daily_basic", DAY) is None


@pytest.mark.parametrize("payload", [{"code": 0, "data": None}, None, [], {}])
async def test_malformed_page(app, monkeypatch, payload):
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=payload))
    result = await app.call("tushare_download", datasets=["daily"], day=DAY)
    assert not result.success
    assert "Malformed" in result.metadata["failures"][0]["error"]


async def test_shifted_index_restarts_only_the_current_code(client, monkeypatch):
    def response(*days, more=False):
        return {
            "code": 0,
            "data": {
                "fields": ["ts_code", "trade_date"],
                "items": [["IXIC", d] for d in days],
                "has_more": more,
            },
        }

    shifted = [response("20240102", "20240101", more=True), response("20240102")]
    provider = AsyncMock(
        side_effect=[*shifted, response(DAY, "20240102", more=True), response("20240102", "20240101")]
    )
    monkeypatch.setattr(tushare, "request", provider)
    sleep = AsyncMock()
    monkeypatch.setattr(tushare.asyncio, "sleep", sleep)
    frame = await client.fetch("index_global", {"ts_code": "IXIC"})
    assert frame.trade_date.tolist() == [DAY, "20240102", "20240101"]
    assert [c.kwargs["json"]["params"]["offset"] for c in provider.await_args_list] == [0, 1, 0, 1]
    sleep.assert_awaited_once_with(2)
    provider.reset_mock()
    provider.side_effect = shifted * 3
    with pytest.raises(ValueError, match="Changed Tushare page boundary"):
        await client.fetch("index_global", {"ts_code": "IXIC"})
    assert provider.await_count == 6
    provider.reset_mock()
    provider.side_effect = shifted
    with pytest.raises(ValueError, match="Changed Tushare page boundary"):
        await client.fetch("us_daily", {"ts_code": "IXIC"})
    assert provider.await_count == 2
