"""Keep quality views and consensus checks independent of raw market records."""

import pandas as pd
import pytest

from finance_mcp import Market

from .samples import CODE, DAY


async def test_premarket_quality_is_evidence_not_a_fill(app, client):
    store = client.store
    codes = ["FULL", "NULL", "HALT", "RESUME", "IPO", "PARTIAL", "STALE", "FUTURE", "DELISTED"]
    previous = "20231229"
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame(
            {
                "ts_code": codes,
                "list_date": [
                    DAY if c == "IPO" else "20240104" if c == "FUTURE" else previous for c in codes
                ],
                "list_status": ["L"] * 8 + ["D"],
                "delist_date": [None] * 8 + [DAY],
            }
        ),
    )
    store.publish(
        "suspend_d",
        DAY,
        pd.DataFrame(
            {
                "ts_code": ["HALT", "RESUME", "RESUME", "PARTIAL", "STALE"],
                "trade_date": DAY,
                "suspend_type": ["S", "S", "R", "S", "S"],
                "suspend_timing": [None, None, None, "09:45-10:15", None],
            }
        ),
    )
    store.publish(
        "trade_cal",
        "static",
        pd.DataFrame([{"cal_date": DAY, "exchange": "SSE", "is_open": 1, "pretrade_date": previous}]),
    )
    store.publish("daily", previous, pd.DataFrame([{"ts_code": "NULL", "trade_date": previous, "close": 12}]))
    store.publish(
        "stk_auction",
        DAY,
        pd.DataFrame(
            {
                "ts_code": ["NULL", "RESUME", "IPO"],
                "trade_date": DAY,
                "vol": [0, 120, 100],
                "pre_close": [12, 11, 10],
            }
        ),
    )
    store.publish(
        "rt_min_0930",
        DAY,
        pd.DataFrame([{"ts_code": "STALE", "trade_time": "2024-01-03 09:30:00", "vol": 120}]),
    )
    raw = pd.DataFrame(
        {
            "ts_code": ["FULL", "NULL"],
            "trade_date": DAY,
            "pre_close": [10, None],
            "up_limit": 11,
            "down_limit": 9,
        }
    )
    version = store.publish("stk_premarket", DAY, raw)["revision"]
    args = {"dataset": "stk_premarket", "partition": DAY}
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    info = check["partition"]
    assert info["missing"] == ["IPO", "PARTIAL", "RESUME", "STALE"]
    assert info["expected"] == 6
    q = info["quality"]
    assert q["suspended"] == ["HALT"]
    assert q["traded_missing"] == ["IPO", "RESUME", "STALE"]
    assert q["resumed_missing"] == ["RESUME"]
    assert q["listing_day_missing"] == ["IPO"]
    assert q["flagged"] == q["missing_fields"]["pre_close"] == q["references"] == 1
    report = (await app.call("tushare_read", **args, view="quality", offset=1, limit=1)).answer
    (row,) = report["rows"]
    assert row["quality_flags"] == ["pre_close"]
    assert row["pre_close"] is None
    assert row["reference_pre_close"] == 12
    assert row["reference_observed_at"]
    early = (
        await app.call("tushare_read", **args, view="quality", reference_as_of="2024-01-03T09:25:00+08:00")
    ).answer
    assert early["partition"]["quality"]["references"] == 0
    assert early["rows"][1]["reference_pre_close"] is None
    assert not (
        await app.call("tushare_read", **args, view="quality", reference_as_of="2024-01-03T09:25:00")
    ).success
    assert not (await app.call("tushare_read", **args, reference_as_of="2024-01-03T09:25:00+08:00")).success
    plain = (await app.call("tushare_read", **args)).answer
    assert "quality_flags" not in plain["rows"][0]
    assert plain["rows"][1]["pre_close"] is None
    assert store.info("stk_premarket", DAY)["revision"] == version
    store.publish("daily", previous, pd.DataFrame([{"ts_code": "NULL", "trade_date": previous, "close": 11}]))
    assert (await app.call("tushare_coverage", **args)).answer["partition"]["quality"]["references"] == 0


async def test_premarket_missing_dependencies_and_optional_data(app, client):
    store = client.store
    args = {"dataset": "stk_premarket", "partition": DAY}
    raw = pd.DataFrame(
        [{"ts_code": CODE, "trade_date": DAY, "pre_close": 10, "up_limit": 11, "down_limit": 9}]
    )
    store.publish("stk_premarket", DAY, raw)
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).success
    store.publish(
        "stock_basic", "static", pd.DataFrame([{"ts_code": CODE, "list_date": DAY, "list_status": "L"}])
    )
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    store.publish("stk_premarket", DAY, raw.assign(pre_close=None))
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    assert not check["partition"]["missing"]
    assert check["partition"]["quality"]["missing_fields"]["pre_close"] == 1
    assert check["partition"]["quality"]["references"] == 0


@pytest.mark.parametrize(
    "dataset", ["us_daily", "us_daily_adj", "hk_daily", "hk_daily_adj", "us_etf_daily", "index_global"]
)
async def test_price_quality_reports_before_paging_without_altering_raw(app, client, dataset):
    part = "static" if dataset == "index_global" else DAY
    args = {"dataset": dataset, "partition": part}
    df = pd.DataFrame(
        {
            "ts_code": ["AACTF", "SPX", "XIN9", "OK", "ZERO"],
            "trade_date": DAY,
            "open": [None, 10, 13, 10, 0],
            "close": [0, 7, 9, 10, 0],
            "high": [None, 12, 12, 12, 0],
            "low": [None, 8, 8, 8, 0],
            "vol": [10, 20, 30, 40, 0],
        }
    )
    info = client.store.publish(dataset, part, df)
    coverage = (await app.call("tushare_coverage", **args)).answer
    assert not coverage["complete"]
    assert coverage["partition"]["quality"] == {
        "flagged": 3,
        "incomplete_ohlc": 1,
        "zero_close": 1,
        "outside_range": 2,
    }
    result = (
        await app.call("tushare_read", **args, view="quality", limit=1, columns=["quality_flags", "close"])
    ).answer
    assert result["rows"] == [{"quality_flags": ["incomplete_ohlc", "zero_close"], "close": 0}]
    assert result["partition"]["quality"] == coverage["partition"]["quality"]
    assert "quality_flags" not in (await app.call("tushare_read", **args)).answer["rows"][0]
    assert client.store.info(dataset, part)["revision"] == info["revision"]
    client.store.publish(dataset, part, df.tail(2))
    assert (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_quality_view_excludes_conflicts_and_rejects_other_partitions(app, client):
    df = pd.DataFrame(
        {
            "ts_code": ["CRIS", "CRIS", "OK"],
            "trade_date": DAY,
            "open": 1,
            "close": 1,
            "high": 1,
            "low": 1,
            "vol": [10, 11, 12],
        }
    )
    client.store.publish("us_daily", DAY, df, status="conflicted")
    args = {"dataset": "us_daily", "partition": DAY, "view": "quality"}
    result = (await app.call("tushare_read", **args)).answer
    assert [r["ts_code"] for r in result["rows"]] == ["OK"]
    assert result["partition"]["excluded_rows"] == 2
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert not (await app.call("tushare_read", dataset="daily", partition=DAY, view="quality")).success
    custom = DAY + "-abcdef0123456789"
    client.store.publish("stk_premarket", custom, df.head(1))
    assert (await app.call("tushare_coverage", dataset="stk_premarket", partition=custom)).answer["complete"]
    assert not (
        await app.call("tushare_read", dataset="stk_premarket", partition=custom, view="quality")
    ).success


def test_premarket_only_reads_authorized_inputs(tmp_path, monkeypatch):
    from finance_mcp.plugins.finance.data.tushare.quality.partition import inspect_partition

    store = Market(tmp_path)
    row = pd.DataFrame(
        [{"ts_code": CODE, "trade_date": DAY, "pre_close": None, "up_limit": 12, "down_limit": 9}]
    )
    info = store.publish("stk_premarket", DAY, row)
    store.publish(
        "stock_basic", "static", pd.DataFrame([{"ts_code": CODE, "list_date": DAY, "list_status": "L"}])
    )
    original = store.info

    def authorized(name, *args):
        assert name in {"stock_basic", "stk_premarket"}
        return original(name, *args)

    monkeypatch.setattr(store, "info", authorized)
    check, _ = inspect_partition(store, "stk_premarket", DAY, info, None, {"stock_basic"})
    assert check["quality"]["references"] == 0
    assert set(check["quality"]["sources"]) == {"stock_basic"}


async def test_quality_distinguishes_literal_na_and_missing_symbol(app, client):
    data = pd.DataFrame(
        {"ts_code": ["NA", None], "trade_date": DAY, "open": 1, "close": 1, "high": 1, "low": 1, "vol": 2}
    )
    client.store.publish("us_daily", DAY, data)
    args = {"dataset": "us_daily", "partition": DAY, "view": "quality"}
    report = (await app.call("tushare_read", **args)).answer
    assert report["partition"]["quality"]["missing_key"] == 1
    assert report["rows"][0]["ts_code"] == "NA"
    assert report["rows"][0]["quality_flags"] == []
    assert report["rows"][1]["quality_flags"] == ["missing_key"]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_consensus_is_strict_per_field_and_exchange(app, client):
    raw = pd.DataFrame(
        {
            "ts_code": ["B", "A", "A", "A"],
            "trade_date": DAY,
            "exchange": ["X", "Y", "X", "X"],
            "close": [8, 3, 2, 2],
            "vol": [4, 1, 1, 2],
            "pb": [None, 0, 11, None],
            "pe": [None, 1, None, 12],
        }
    )
    name = "us_adjfactor"
    rev = client.store.publish(name, DAY, raw, status="conflicted")["revision"]
    args = {"dataset": name, "partition": DAY, "view": "consensus"}
    result = (await app.call("tushare_read", **args, limit=1)).answer
    assert result["partition"]["raw_rows"] == 4
    assert result["partition"]["rows"] == 3
    assert result["partition"]["disputed_keys"] == 1
    assert result["rows"] == [
        {
            "ts_code": "A",
            "trade_date": DAY,
            "exchange": "X",
            "close": 2,
            "vol": None,
            "pb": None,
            "pe": None,
            "conflict_fields": ["vol", "pb", "pe"],
        }
    ]
    rest = (
        await app.call("tushare_read", **args, offset=1, columns=["close", "pb", "conflict_fields"])
    ).answer["rows"]
    assert rest == [
        {"close": 3, "pb": 0, "conflict_fields": []},
        {"close": 8, "pb": None, "conflict_fields": []},
    ]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert client.store.info(name, DAY)["revision"] == rev
    assert not (await app.call("tushare_read", dataset=name, partition=DAY)).success
    assert not (await app.call("tushare_read", dataset="daily", partition=DAY, view="consensus")).success
    client.store.publish(name, DAY, raw.assign(exchange=None))
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]


async def test_premarket_share_change_and_dated_resumption_evidence(app, client):
    store = client.store
    prev = "20240102"
    store.publish(
        "trade_cal", "static", pd.DataFrame([{"cal_date": DAY, "pretrade_date": prev, "is_open": 1}])
    )
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame(
            {"ts_code": ["A", "B", "R", "IPO"], "list_date": [prev, prev, prev, DAY], "list_status": "L"}
        ),
    )
    store.publish("suspend_d", DAY, pd.DataFrame({"ts_code": ["R"], "suspend_type": "R"}))
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": ["R", "A"], "pre_close": [11, 12], "vol": 1}))
    store.publish("daily", DAY, pd.DataFrame({"ts_code": ["R"], "pre_close": [11], "vol": 1}))
    store.publish("daily", prev, pd.DataFrame({"ts_code": ["A"], "close": 12}))
    store.publish(
        "stk_premarket", prev, pd.DataFrame({"ts_code": ["A", "B"], "total_share": 5, "float_share": 4})
    )
    raw = pd.DataFrame(
        {
            "ts_code": ["A", "B", "IPO"],
            "trade_date": DAY,
            "total_share": 5,
            "float_share": [5, 4, 2],
            "pre_close": None,
            "up_limit": 11,
            "down_limit": 9,
        }
    )
    store.publish("stk_premarket", DAY, raw)
    args = {"dataset": "stk_premarket", "partition": DAY, "view": "quality"}
    result = (await app.call("tushare_read", **args)).answer
    q = result["partition"]["quality"]
    assert result["partition"]["missing"] == ["R"]
    assert q["pre_close_contexts"] == {"share_change": 1, "unknown": 1, "listing": 1}
    assert q["post_close_references"]["R"]["reference_pre_close"] == 11
    assert result["rows"][0]["changed_shares"] == ["float_share"]
    assert result["rows"][0]["reference_pre_close"] == 12
    assert len(result["rows"]) == 3
    assert all(r["pre_close"] is None for r in result["rows"])
    early = (await app.call("tushare_read", **args, reference_as_of="2024-01-03T09:25:00+08:00")).answer
    assert not early["partition"]["quality"]["post_close_references"]
    assert early["rows"][0]["pre_close_context"] == "unknown"
    store.publish("daily", DAY, pd.DataFrame({"ts_code": ["R"], "pre_close": [10], "vol": 1}))
    assert not (await app.call("tushare_read", **args)).answer["partition"]["quality"][
        "post_close_references"
    ]
