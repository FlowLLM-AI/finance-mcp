"""Validate stock and fund symbol changes against historical evidence."""

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.plugins.finance.data.tushare.collection import batches
from finance_mcp.plugins.finance.data.tushare.quality import minutes
from finance_mcp.plugins.finance.data.tushare.quality.aliases import historical_codes
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid

from .samples import DAY, daily_quote


@pytest.mark.parametrize(
    ("new", "old", "last", "start"),
    [
        ("302132.SZ", "300114.SZ", "20250214", "20250217"),
        ("001914.SZ", "000043.SZ", "20191213", "20191216"),
        ("001872.SZ", "000022.SZ", "20181220", "20181226"),
        ("601360.SH", "601313.SH", "20180214", "20180228"),
        ("601607.SH", "600849.SH", "20100203", "20100305"),
    ],
)
def test_stock_alias_trading_dates(new, old, last, start):
    import polars as pl

    rows = [daily_quote(code, last) for code in (new, old)]
    both = {new, old}
    assert historical_codes(pl.DataFrame(rows), last, both, fund=False) == {old}
    current = pl.DataFrame([daily_quote(c, start) for c in both])
    assert historical_codes(current, start, both, fund=False) == both
    assert historical_codes(pl.DataFrame(rows[:1]), last, {new}, fund=False) == {old}
    assert historical_codes(pl.DataFrame(rows[1:]), last, {old}, fund=False) == {old}
    assert historical_codes(pl.DataFrame([*rows, rows[0]]), last, both, fund=False) == both


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "vol", "amount", "trade_date"])
def test_stock_alias_requires_complete_identical_daily_values(field):
    import polars as pl

    new = daily_quote("302132.SZ", DAY)
    old = daily_quote("300114.SZ", DAY)
    codes = {new["ts_code"], old["ts_code"]}
    different = pl.DataFrame([new, old | {field: "20240102" if field == "trade_date" else 7}])
    assert historical_codes(different, DAY, codes, fund=False) == codes
    frame = pl.DataFrame([new, old])
    assert historical_codes(frame.drop(field), DAY, codes, fund=False) == codes
    for value in (None, float("nan"), float("inf"), -1):
        bad = frame.with_columns(pl.lit(value).alias(field))
        assert historical_codes(bad, DAY, codes, fund=False) == codes


async def test_historical_minute_aliases_and_incomplete_retry(app, client, monkeypatch):
    day = "20250214"
    new, old = "302132.SZ", "300114.SZ"
    store = client.store
    source = pd.DataFrame([daily_quote(c, day) for c in (new, old, "800001.BJ")])
    daily = store.publish("daily", day, source)
    incomplete = False

    async def query(endpoint, params, fields, *, guard=None):
        assert endpoint == "stk_mins"
        assert params["ts_code"] == old
        points = sorted(grid(day, params["freq"]))
        if incomplete:
            points[1] = points[0]
        return pd.DataFrame(
            {
                "ts_code": old,
                "trade_time": points,
                "open": 10,
                "high": 12,
                "low": 9,
                "close": 11,
                "vol": 1,
                "amount": 10,
            }
        )

    monkeypatch.setattr(client, "query", query)
    request = {"datasets": ["stk_mins", "stk_mins_1min"], "day": day}
    result = await app.call("tushare_download", **request)
    assert result.success, result
    assert len(result.answer) == 3
    for freq, count in [("1min", 241), ("5min", 49), ("15min", 17)]:
        name = "stk_mins_" + freq
        info = store.info(name, day)
        assert (info["raw_expected"], info["expected"], info["aliases"]) == (2, 1, {new: old})
        rows = store.snapshot([name], day, day).table(name, day)
        assert rows["ts_code"].to_list() == [old] * count
    assert store.info("daily", day)["revision"] == daily["revision"]
    assert store.snapshot(["daily"], day, day).table("daily", day).height == 3

    before = store.info("stk_mins_1min", day)
    incomplete = True
    assert not (await app.call("tushare_download", datasets=["stk_mins_1min"], day=day)).success
    assert store.info("stk_mins_1min", day) == before


def test_historical_minutes_use_pinned_daily_revision_and_keep_unconfirmed_funds(tmp_path):
    store = Market(tmp_path)
    day = "20161014"
    codes = ["601360.SH", "001872.SZ", "000022.SZ"]
    source = pd.DataFrame([daily_quote(c, day) for c in codes])
    store.publish("daily", day, source)
    targets, first, _ = minutes.minute_requirements(store, "a_stock", day, "1min", {})
    assert targets == ["000022.SZ", "601313.SH"]
    source.loc[1, "vol"] += 1
    store.publish("daily", day, source)
    targets, second, _ = minutes.minute_requirements(store, "a_stock", day, "1min", {})
    assert targets == ["000022.SZ", "001872.SZ", "601313.SH"]
    assert second != first
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["160641.SZ"], "list_date": ["20250708"]}))
    store.publish("fund_daily", day, pd.DataFrame({"ts_code": ["160641.SZ"]}))
    assert minutes.minute_requirements(store, "a_etf", day, "1min", {})[0] == ["160641.SZ"]


@pytest.mark.parametrize(
    ("new", "old", "day", "end", "kind"),
    [
        ("160513.SZ", "150043.SZ", "20140609", "20140610", "historical_share_classes"),
        ("161505.SZ", "150079.SZ", "20140424", "20140425", "historical_share_classes"),
        ("160812.SZ", "184690.SZ", "20140403", "20140404", "aliases"),
        ("160813.SZ", "184699.SZ", "20141104", "20141105", "aliases"),
        ("160918.SZ", "184691.SZ", "20140409", "20140410", "aliases"),
        ("160919.SZ", "184701.SZ", "20141225", "20141226", "aliases"),
        ("160641.SZ", "184801.SZ", "20240814", "20250708", "aliases"),
        ("159925.SZ", "184688.SZ", "20130208", "20130218", "aliases"),
        ("160133.SZ", "184698.SZ", "20140702", "20140703", "aliases"),
        ("165313.SZ", "150003.SZ", "20130315", "20130318", "aliases"),
        ("160916.SZ", "150002.SZ", "20120724", "20120727", "aliases"),
        ("160512.SZ", "184705.SZ", "20110421", "20110422", "aliases"),
        ("160211.SZ", "184703.SZ", "20091016", "20091019", "aliases"),
        ("161810.SZ", "184706.SZ", "20090630", "20090701", "aliases"),
    ],
)
def test_historical_fund_listing_and_share_classes(new, old, day, end, kind):
    import polars as pl

    both = pl.DataFrame([daily_quote(c, day) for c in (new, old)])
    details = {}
    assert historical_codes(both, day, {new}, fund=True, details=details) == {old}
    assert details[kind] == {new: old}
    assert details["expected_volume"] == {old: 12300}
    assert details["raw_missing"] == [new]
    if kind == "historical_share_classes":
        assert "aliases" not in details
    assert historical_codes(both.head(1), day, {new}, fund=True) == {new}
    assert historical_codes(both.tail(1), day, set(), fund=True) == {old}
    conflict = both.with_columns(pl.Series("vol", [123, 124]))
    assert historical_codes(conflict, day, {new}, fund=True) == {new, old}
    expired = both.with_columns(pl.lit(end).alias("trade_date"))
    assert historical_codes(expired, end, {new}, fund=True) == {new}


@pytest.mark.parametrize(
    ("source", "symbol", "day"),
    [
        ("1618111.SZ", "161811.SZ", "20091030"),
        ("1642051.SZ", "164205.SZ", "20150506"),
        ("1601231.SZ", "160123.SZ", "20160816"),
        ("5010021.SH", "501002.SH", "20181224"),
        ("5020001.SH", "502000.SH", "20181224"),
        ("5020201.SH", "502020.SH", "20181224"),
        ("5020561.SH", "502056.SH", "20181224"),
        ("161022A.SZ", "161022.SZ", "20210816"),
        ("1610221.SZ", "161022.SZ", "20240130"),
    ],
)
def test_fund_daily_variant_requires_listed_minute_symbol(tmp_path, source, symbol, day):
    store = Market(tmp_path)
    quote = daily_quote(source, day)
    store.publish("fund_daily", day, pd.DataFrame([quote]))
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["510300.SH"]}))
    assert minutes.minute_requirements(store, "a_etf", day, "1min", {})[0] == []
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [symbol]}))
    details = {}
    assert minutes.minute_requirements(store, "a_etf", day, "1min", details)[0] == [symbol]
    assert details["aliases"] == {source: symbol}
    assert details["expected_volume"] == {symbol: 12300}
    assert details["raw_expected"] == 0
    assert details["expected"] == 1
    assert store.snapshot(["fund_daily"], day, day).table("fund_daily", day)["ts_code"].to_list() == [source]


def test_fund_variants_keep_native_quotes_and_reject_ambiguous_inputs():
    import polars as pl

    source, symbol, day = "161022A.SZ", "161022.SZ", "20210816"
    quote = daily_quote(source, day)
    for date in ("20210815", "20210817"):
        frame = pl.DataFrame([daily_quote(source, date)])
        assert not historical_codes(frame, date, set(), fund=True, fund_symbols={symbol})
    unknown = pl.DataFrame([daily_quote("161022B.SZ", day)])
    assert not historical_codes(unknown, day, set(), fund=True, fund_symbols={symbol})
    assert not historical_codes(pl.DataFrame([quote]), day, set(), fund=False)
    both = pl.DataFrame([quote, dict(daily_quote(symbol, day), vol=456)])
    details = {}
    assert historical_codes(both, day, {symbol}, fund=True, fund_symbols={symbol}, details=details) == {
        symbol
    }
    assert not details
    for rows in (
        [quote, quote],
        [dict(quote, vol=-1)],
        [dict(quote, trade_date="20210817")],
        [{"ts_code": source}],
    ):
        with pytest.raises(ValueError, match="fund_daily"):
            historical_codes(pl.DataFrame(rows), day, set(), fund=True, fund_symbols={symbol})


@pytest.mark.parametrize(
    ("new", "old", "day", "market"),
    [
        ("601360.SH", "601313.SH", "20161014", "stk"),
        ("001872.SZ", "000022.SZ", "20131114", "stk"),
        ("160919.SZ", "184701.SZ", "20140916", "etf"),
        ("160513.SZ", "150043.SZ", "20130402", "etf"),
        ("1601231.SZ", "160123.SZ", "20150305", "etf"),
    ],
)
async def test_minute_download_keeps_historical_code_and_checks_volume(
    app, client, monkeypatch, tmp_path, new, old, day, market
):
    store = client.store
    rows = [daily_quote(new, day)]
    source = "daily"
    if market == "etf":
        source = "fund_daily"
        if new == "1601231.SZ":
            store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [old]}))
        else:
            store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [new]}))
            rows.append(daily_quote(old, day))
    store.publish(source, day, pd.DataFrame(rows))
    extra = 0

    async def query(endpoint, params, fields, *, guard=None):
        assert endpoint == market + "_mins"
        assert params["ts_code"] == old
        points = sorted(grid(day, params["freq"]))
        bars = pd.DataFrame(
            {
                "ts_code": old,
                "trade_time": points,
                "open": 10,
                "high": 12,
                "low": 9,
                "close": 11,
                "vol": 0,
                "amount": 0,
            }
        )
        bars.loc[1, "vol"] = 12300 + extra
        return bars

    monkeypatch.setattr(client, "query", query)
    datasets = [market + "_mins", market + "_mins_1min"]
    result = await app.call("tushare_download", datasets=datasets, day=day)
    assert result.success, result
    assert len(result.answer) == 3
    for item in result.answer:
        name = item["dataset"]
        assert item["expected_volume"] == {old: 12300}
        assert item["raw_missing"] == ([] if new == "1601231.SZ" else [new])
        assert set(store.snapshot([name], day, day).table(name, day)["ts_code"]) == {old}
    name = datasets[1]
    before = store.info(name, day)
    extra = 1
    retry = await app.call("tushare_download", datasets=[name], day=day)
    assert not retry.success
    assert "volume mismatch" in retry.metadata["failures"][0]["error"]
    assert store.info(name, day) == before
    cached = tmp_path / "batch.parquet"
    bad = await query(datasets[0], {"ts_code": old, "freq": "1min"}, ())
    bad.assign(freq="1min").to_parquet(cached)
    assert batches.read_batch(cached, day, "1min", [old], before["expected_volume"]) is None
