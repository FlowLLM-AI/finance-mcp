"""Reconcile fund minute volume and explain reviewed tail exceptions."""

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.plugins.finance.data.tushare.collection import batches
from finance_mcp.plugins.finance.data.tushare.quality import minutes
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid, minute_gaps

from .samples import CODE, DAY, daily_quote


@pytest.mark.parametrize(
    ("market", "code", "control"),
    [("a_stock", "601328.SH", "000001.SZ"), ("a_etf", "510300.SH", "501018.SH")],
)
async def test_shanghai_15min_retries_native_volume_and_preserves_old_revision(
    app, client, monkeypatch, market, code, control
):
    day = "20240614"
    fund = market == "a_etf"
    api = "etf_mins" if fund else "stk_mins"
    daily = "fund_daily" if fund else "daily"
    target = api + "_15min"
    store = client.store
    if fund:
        store.publish("etf_basic", "static", pd.DataFrame({"ts_code": [code, control]}))
    info = store.publish(
        daily, day, pd.DataFrame([daily_quote(code, day) | {"vol": 5593514.93}, daily_quote(control, day)])
    )

    def bars(symbol, freq, total):
        frame = pd.DataFrame(
            {"trade_time": sorted(grid(day, freq)), "freq": freq, **daily_quote(symbol, day)}
        )
        frame["vol"] = 0
        frame.loc[1, "vol"] = total
        return frame

    inflated = bars(code, "15min", 55935150200)
    untouched = bars(control, "15min", 12301)
    previous = store.publish(target, day, pd.concat([inflated, untouched]))
    args = {"dataset": target, "partition": day}
    check = (await app.call("tushare_coverage", **args)).answer
    assert not check["complete"]
    assert check["partition"]["missing"] == [code]
    assert check["partition"]["shanghai_volume_check"] == {
        "source": daily,
        "symbols": 1,
        "revision": info["revision"],
    }
    codes, _, checks = minutes.minute_requirements(store, market, day, "15min", {})
    cached = store.state(target, day) / "partial" / "stale.parquet"
    batches.save_batch(cached, [inflated, untouched])
    assert batches.read_batch(cached, day, "15min", codes, checks) is None
    calls = []
    fixed = False

    async def query(endpoint, params, fields, **kwargs):
        freq, symbols = params["freq"], params["ts_code"].split(",")
        if freq == "5min":
            return pd.concat([bars(c, freq, 1) for c in symbols])
        calls.append(symbols)
        if fixed and symbols == [code]:
            return bars(code, freq, 559351493)
        return pd.concat([untouched if c == control else inflated for c in symbols])

    monkeypatch.setattr(client, "query", query)
    request = {"datasets": [api], "day": day}
    assert not (await app.call("tushare_download", **request)).success
    assert store.info(target, day)["revision"] == previous["revision"]
    assert calls == [sorted([code, control]), [code]]
    fixed = True
    assert (await app.call("tushare_download", **request)).success
    assert calls[-1] == [code]
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    result = store.snapshot([target], day, day).table(target, day).to_pandas()
    assert result.groupby("ts_code").vol.sum().to_dict() == {code: 559351493, control: 12301}
    assert result.amount.eq(135).all()


def test_shanghai_volume_scope_and_daily_evidence(tmp_path):
    store = Market(tmp_path)
    day = "20240403"
    codes = ["510300.SH", "560000.SH", "588000.SH", "501018.SH", "159915.SZ", "184801.SZ"]
    rows = [daily_quote(c, day) for c in codes]
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": codes[:-1]}))
    store.publish("fund_daily", day, pd.DataFrame(rows))
    details = {}
    _, _, volumes = minutes.minute_requirements(store, "a_etf", day, "15min", details)
    assert volumes == dict.fromkeys([*codes[:3], codes[-1]], 12300)
    assert details["expected_volume"] == {"184801.SZ": 12300}
    for freq in ["1min", "5min"]:
        assert minutes.minute_requirements(store, "a_etf", day, freq, {})[2] == {"184801.SZ": 12300}
    store.publish("daily", DAY, pd.DataFrame([daily_quote(CODE, DAY)]))
    assert not minutes.minute_requirements(store, "a_stock", DAY, "15min", {})[2]
    row = daily_quote(CODE, day)
    for invalid in [[row, row], [row | {"vol": None}], [row | {"trade_date": DAY}], [row | {"vol": 1.001}]]:
        store.publish("daily", day, pd.DataFrame(invalid))
        with pytest.raises(ValueError, match="daily"):
            minutes.minute_requirements(store, "a_stock", day, "15min", {})


@pytest.mark.parametrize("step", [1, 5, 15])
def test_reviewed_etf_tail_is_specific_to_unchanged_references_and_bars(tmp_path, step):
    store = Market(tmp_path / "data")
    day, following, code = "20200225", "20200226", "184801.SZ"
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["160641.SZ"]}))
    daily = pd.DataFrame(
        [
            {
                "ts_code": code,
                "trade_date": day,
                "pre_close": 91.898,
                "open": 91.8,
                "high": 91.974,
                "low": 91.8,
                "close": 91.936,
                "vol": 270.0,
                "amount": 2479.257,
            }
        ]
    )
    rev = store.publish("fund_daily", day, daily)["revision"]
    freq = f"{step}min"

    def units():
        return minutes.minute_requirements(store, "a_etf", day, freq, {})[2][code]

    assert units() == 27000
    next_quote = daily.assign(trade_date=following, pre_close=91.816)
    store.publish("fund_daily", following, next_quote)
    details = {}
    codes, _, volumes = minutes.minute_requirements(store, "a_etf", day, freq, details)
    assert codes == [code]
    assert volumes == {code: 28100}
    assert details["volume_exceptions"][code]["daily_revision"] == rev
    bars = pd.DataFrame(
        {
            "ts_code": code,
            "trade_time": sorted(grid(day, freq)),
            "freq": freq,
            "open": 91.936,
            "high": 91.95,
            "low": 91.8,
            "close": 91.936,
            "vol": 0,
            "amount": 0.0,
        }
    )
    bars.loc[1, ["vol", "amount"]] = [27000, 2479257.50]
    bars.loc[len(bars) - 1, ["close", "vol", "amount"]] = [91.816, 1100, 101033.4]
    assert not minute_gaps(bars.iloc[::-1], day, freq, codes, volumes, details["volume_exceptions"])
    for field, value in (("vol", 1099), ("amount", 101034), ("close", 91.82)):
        bad = bars.copy()
        bad.loc[len(bars) - 1, field] = value
        assert minute_gaps(bad, day, freq, codes, volumes, details["volume_exceptions"]) == [code]
    name = f"etf_mins_{freq}"
    info = store.publish(name, day, bars, **details)
    assert not minutes.minute_coverage(store, "a_etf", name, day, info)["missing"]
    store.publish("fund_daily", day, daily.assign(amount=2479.258))
    assert units() == 27000
    with pytest.raises(ValueError, match="Changed fund_daily reference"):
        minutes.check_tail_revisions(store, details["volume_exceptions"])
    check = minutes.minute_coverage(store, "a_etf", name, day, info)
    assert check["missing"] == [code]
    assert "volume_exceptions" not in check
    store.publish("fund_daily", day, daily)
    store.publish("fund_daily", following, next_quote.assign(pre_close=91.936))
    assert units() == 27000
    assert (store.info("fund_daily", day) or {})["revision"] == rev
    # A revised daily matching the minute volume must not re-enable T33 by coincidence.
    store.publish("fund_daily", day, daily.assign(vol=281.0))
    corrected = store.publish(name, day, bars.assign(amount=0.0))
    ordinary = minutes.minute_coverage(store, "a_etf", name, day, corrected)
    assert not ordinary["missing"]
    assert "volume_exceptions" not in ordinary


async def test_fund_tail_references_preserve_sources_and_require_confirmation(app, client):
    name, day, code = "fund_daily", "20200225", "159001.SZ"
    st = client.store

    def daily(date, pre=10.0):
        return pd.DataFrame(
            {
                "ts_code": [code],
                "trade_date": date,
                "vol": 229.0,
                "amount": 229.0,
                "pre_close": pre,
                "open": 10.0,
                "high": 10.0,
                "low": 10.0,
                "close": 10.0,
            }
        )

    version = st.publish(name, day, daily(day))["revision"]
    for later in ("20200226", "20200227", "20200228"):
        st.publish(name, later, daily(later))
    for step in (1, 5, 15):
        freq = f"{step}min"
        times = sorted(grid(day, freq))
        bars = pd.DataFrame(
            {
                "ts_code": code,
                "trade_time": times,
                "freq": freq,
                "open": 10.0,
                "low": 10.0,
                "high": 10.0,
                "close": 10.0,
                "vol": [100] + [step * 100] * (len(times) - 1),
            }
        )
        bars["amount"] = bars.vol * 10.0
        st.publish("etf_mins_" + freq, day, bars.iloc[::-1])
    args = {"dataset": name, "partition": day, "view": "quality"}

    async def read(**kwargs):
        result = await app.call("tushare_read", **args, **kwargs)
        assert result.success, result.metadata
        return result.answer["rows"][0]

    for job in ("tushare_read", "tushare_coverage"):
        assert not app.config.jobs[job].expose
    row = await read()
    assert row["quality_flags"] == ["daily_volume_short"]
    assert row["cutoff_evidence"] == "through_1448"
    assert row["vol"] == 229
    assert row["reference_vol"] == 241
    assert row["reference_amount"] == 241
    assert row["reference_close"] == 10
    assert row["next_trade_date"] == "20200226"
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_coverage", dataset=name, partition=day)).answer["complete"]
    assert (
        "reference_close"
        not in (await app.call("tushare_read", dataset=name, partition=day)).answer["rows"][0]
    )
    assert st.info(name, day)["revision"] == version
    assert not (await app.call("tushare_read", dataset=name, partition="20200226", view="quality")).success
    early = await read(reference_as_of="2020-02-25T15:00:00+08:00")
    assert early["reference_close"] is None
    assert early["cutoff_evidence"] is None
    coverage = await app.call("tushare_coverage", **args, reference_as_of="2020-02-25T15:00:00+08:00")
    assert coverage.answer["partition"]["quality"]["withheld"]
    assert not coverage.answer["complete"]
    assert (await read(reference_as_of=row["reference_observed_at"]))["reference_close"] == 10.0
    st.publish(name, day, daily(day).assign(vol=241.0, amount=241.0, close=9.9))
    same_volume = await read()
    assert same_volume["quality_flags"] == ["daily_close_mismatch", "unconfirmed_amount"]
    assert same_volume["reference_amount"] is None
    assert same_volume["reference_close"] == 10.0
    st.publish(name, day, daily(day))
    st.publish(name, "20200226", daily("20200226", 9.0))
    assert (await read())["reference_close"] is None
    st.publish(name, "20200226", daily("20200226").assign(ts_code="B.SZ"))
    assert (await read())["next_trade_date"] == "20200227"
    st.publish(name, day, daily(day).assign(vol=229.5, amount=229.5))
    assert (await read())["cutoff_evidence"] == "within_1449"
    st.publish(name, day, daily(day).assign(vol=229.5, amount=291.0))
    uncertain = await read()
    assert uncertain["reference_amount"] is None
    assert uncertain["reference_close"] == 10
    shifted = bars.copy()
    shifted.loc[[1, 2], "vol"] = [1400, 1600]
    st.publish("etf_mins_15min", day, shifted)
    assert (await read())["reference_vol"] is None
    st.publish("etf_mins_15min", day, bars.iloc[1:])
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
