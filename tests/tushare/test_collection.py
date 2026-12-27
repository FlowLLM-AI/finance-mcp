"""Select instruments and preserve index and financial history across updates."""

from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.plugins.tushare.components import pro as tushare
from finance_mcp.plugins.tushare.components.pro import TusharePro
from finance_mcp.plugins.tushare.resources.api import API_REGISTRY

from .samples import CODE, DAY, page


async def test_stock_basic_includes_unlisted(app, client, monkeypatch):
    name = "stock_basic"
    fields = API_REGISTRY[name].request_fields
    listed = pd.DataFrame([{"ts_code": CODE, "list_status": "L", "list_date": DAY}], columns=fields)
    unlisted = pd.DataFrame([{"ts_code": "600001.SH", "list_status": "UN"}], columns=fields)
    provider = AsyncMock(side_effect=[listed, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), unlisted])
    monkeypatch.setattr(client, "query", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert [req.args[1]["list_status"] for req in provider.await_args_list] == ["L", "D", "P", "G", "UN"]
    table = client.store.snapshot([name]).table(name)
    assert table.select("list_status", "list_date").rows() == [("L", DAY), ("UN", None)]

    provider.reset_mock()
    provider.side_effect = [unlisted]
    result = await app.call("tushare_download", datasets=[name], params={"list_status": "UN"})
    assert result.success, result
    provider.assert_awaited_once_with(name, {"list_status": "UN"}, fields, paginated=False, guard=None)
    assert client.store.snapshot([name]).table(name).height == 2

    provider.side_effect = [pd.DataFrame(), unlisted]
    result = await app.call("tushare_download", datasets=[name])
    assert not result.success
    assert "Missing required group" in result.metadata["failures"][0]["error"]
    assert client.store.snapshot([name]).table(name).equals(table)


@pytest.mark.parametrize("name", ["index_classify", "index_member_all"])
async def test_incomplete_industry_groups_fail_before_publication(client, monkeypatch, name):
    fields = dict.fromkeys(API_REGISTRY[name].request_fields, "x")
    provider = AsyncMock(side_effect=[pd.DataFrame([fields | {"index_code": "test"}]), pd.DataFrame()])
    monkeypatch.setattr(client, "query", provider)
    with pytest.raises(ValueError, match="Missing required group"):
        await client.fetch(name, {})


async def test_index_codes_from_plugin_and_workspace(client, tmp_path, monkeypatch):
    original_codes = client.index_codes.copy()
    assert original_codes.keys() == {"a_index", "global"}
    codes = {"a_index": ["000016.SH", "000688.SH", "000016.SH"], "global": ["HSI"]}
    components = {"tushare": {"finance-tushare.default": {"settings": {"index_codes": codes}}}}
    async with FinanceMcpApp(workspace={"root": str(tmp_path / "custom")}, components=components) as service:
        custom = await service.graph.get("tushare", "default")
        assert custom.index_codes["a_index"] == ("000016.SH", "000688.SH")
        assert custom.index_codes["global"] == ("HSI",)
        assert client.index_codes == original_codes
        provider = AsyncMock(return_value=pd.DataFrame())
        monkeypatch.setattr(custom, "query", provider)
        for name in ("index_daily", "index_dailybasic", "index_global", "index_weight"):
            result = await service.call("tushare_download", datasets=[name], day=DAY)
            assert result.success, result
            expected = ["HSI"] if name == "index_global" else ["000016.SH", "000688.SH"]
            assert result.answer[0]["empty_codes"] == expected
            assert provider.await_count == len(expected)
            for request, code in zip(provider.await_args_list, expected, strict=True):
                params = (
                    {"index_code": code, "trade_date": DAY} if name == "index_weight" else {"ts_code": code}
                )
                assert request.args[:2] == (name, params)
                assert request.kwargs["paginated"] == (name != "index_weight")
            provider.reset_mock()


async def test_index_empty_codes_and_explicit_override(app, client, monkeypatch):
    name = "index_dailybasic"
    codes = ("000300.SH", "000906.SH")
    monkeypatch.setitem(client.index_codes, "a_index", codes)
    frames = [pd.DataFrame({"ts_code": [code], "trade_date": [DAY]}) for code in codes[:-1]]
    provider = AsyncMock(side_effect=[*frames, pd.DataFrame()])
    monkeypatch.setattr(client, "query", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success
    assert result.answer[0]["empty_codes"] == [codes[-1]]
    assert result.answer[0]["rows"] == len(codes) - 1
    original = client.store.info(name)
    provider.reset_mock()
    provider.side_effect = [pd.DataFrame({"ts_code": ["000016.SH"], "trade_date": [DAY]})]
    result = await app.call("tushare_download", datasets=[name], params={"ts_code": "000016.SH"})
    assert result.success
    assert "empty_codes" not in result.answer[0]
    provider.assert_awaited_once_with(name, {"ts_code": "000016.SH"}, (), paginated=True, guard=None)
    assert client.store.info(name) == original


@pytest.mark.parametrize(
    "groups", [{"a_index": []}, {"global": "SPX"}, {"a_index": ["  "]}, {"other": ["A"]}]
)
def test_invalid_index_codes(groups):
    with pytest.raises(ValueError, match="index_codes"):
        TusharePro(settings={"index_codes": groups})


async def test_financial_indicators_on_closed_announcement_day(app, client, monkeypatch):
    name = "fina_indicator_vip"
    day = "20261031"
    calendar = pd.DataFrame({"cal_date": [day], "exchange": ["SSE"], "is_open": [0]})
    client.store.publish("trade_cal", "static", calendar)
    fields = API_REGISTRY[name].request_fields
    values = {
        "ts_code": CODE,
        "ann_date": day,
        "end_date": "20260930",
        "update_flag": "1",
        "investincome_of_ebt": 0.2,
        "q_investincome_to_ebt": 0.3,
    }
    assert "q_investincome_of_ebt" not in fields
    provider = AsyncMock(return_value=page(fields, [values.get(field) for field in fields]))
    monkeypatch.setattr(tushare, "request", provider)
    result = await app.call("tushare_download", datasets=[name], day=day)
    assert result.success, result
    assert provider.call_args.kwargs["json"]["params"] == {"ann_date": day}
    table = client.store.snapshot([name]).table(name, day)
    assert table.select("investincome_of_ebt", "q_investincome_to_ebt").rows() == [(0.2, 0.3)]


@pytest.mark.parametrize(
    ("market", "codes"),
    [
        ("hk", ["00013.HK", "00013!.HK", "03668!AE.HK"]),
        ("us", ["DNGCF!!!!!!!!!!", "PVILF!AA"]),
    ],
)
async def test_financial_codes_preserved_on_refresh(app, client, monkeypatch, market, codes):
    name = f"{market}_fina_indicator"
    store = client.store
    store.publish(f"{market}_basic", "static", pd.DataFrame({"ts_code": codes}))

    async def fetch(dataset, query, **kwargs):
        assert dataset == name
        row = dict.fromkeys(API_REGISTRY[name].sort_fields, DAY)
        row["ts_code"] = query["ts_code"]
        return pd.DataFrame([row])

    monkeypatch.setattr(client, "fetch", fetch)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert {item["day"] for item in result.answer} == set(codes)
    for code in codes:
        assert (store.root / market / name / f"{code}.parquet").is_file()
        args = {"dataset": name, "partition": code}
        assert (await app.call("tushare_coverage", **args)).answer["complete"]
        read = await app.call("tushare_read", **args, columns=["ts_code"])
        assert read.answer["rows"] == [{"ts_code": code}]


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("daily", "A!B"),
        ("hk_fina_indicator!", "00013.HK"),
        ("hk_fina_indicator", "../00013!.HK"),
        ("us_fina_indicator", "A!B/C"),
        ("us_fina_indicator", "!AA"),
        ("us_fina_indicator", "A" + "!" * 128),
    ],
)
def test_financial_partition_boundaries(tmp_path, name, code):
    store = Market(tmp_path)
    for path in (store.file, store.state):
        with pytest.raises(ValueError, match="Invalid market key"):
            path(name, code)


async def test_earlier_financial_cutoff_preserves_current_history(app, client, monkeypatch):
    name = "us_fina_indicator"
    provider = AsyncMock(
        return_value=pd.DataFrame(
            [
                {
                    "ts_code": "AAPL",
                    "end_date": "20231231",
                    "report_type": "1",
                    "date_type": "Q4",
                    "notice_date": DAY,
                }
            ]
        )
    )
    monkeypatch.setattr(client, "fetch", provider)
    args = {"datasets": [name], "params": {"ts_code": "AAPL"}}
    result = await app.call("tushare_download", day=DAY, **args)
    assert result.success, result
    assert not (await app.call("tushare_download", day="20230101", **args)).success
    assert client.store.info(name, "AAPL")["cutoff"] == DAY
    assert provider.await_count == 1


async def test_incomplete_index_refresh_cannot_replace_full_file(app, client, monkeypatch):
    codes = ["SPX", "IXIC"]
    monkeypatch.setitem(client.index_codes, "global", tuple(codes))
    complete = [pd.DataFrame({"ts_code": [code], "trade_date": [DAY]}) for code in codes]
    monkeypatch.setattr(client, "query", AsyncMock(side_effect=[*complete, complete[0], pd.DataFrame()]))
    assert (await app.call("tushare_download", datasets=["index_global"])).success
    old = client.store.info("index_global")
    partial = await app.call("tushare_download", datasets=["index_global"])
    assert not partial.success
    assert partial.metadata["failures"][0]["empty_codes"] == ["IXIC"]
    assert old == client.store.info("index_global")


async def test_late_margin_reports_exchange_counts_without_overwriting(app, client, monkeypatch):
    name = "margin_detail"
    complete = pd.DataFrame({"trade_date": [DAY] * 3, "ts_code": [CODE, "000001.SZ", "800001.BJ"]})
    monkeypatch.setattr(client, "query", AsyncMock(side_effect=[complete, complete.head(1)]))
    assert (await app.call("tushare_download", datasets=[name], day=DAY)).success
    info = client.store.info(name, DAY)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success
    assert result.answer[0]["status"] == "pending"
    assert result.answer[0]["exchange_rows"] == {"SH": 1, "SZ": 0, "BJ": 0}
    assert client.store.info(name, DAY) == info
