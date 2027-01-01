"""Cross-table evidence cannot change an observed quote or the original live roster."""

from datetime import datetime

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic
from finance_mcp.plugins.finance.data.tushare.audit.checks import fund_roster_review
from finance_mcp.plugins.finance.data.tushare.audit.runner import audit_day
from finance_mcp.plugins.finance.data.tushare.collection import schedule
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid, minute_gaps, minute_requirements
from finance_mcp.plugins.finance.data.tushare.quality.tails import REVIEWED, TAIL_DAY, TAIL_NEXT

from .samples import DAY


@pytest.fixture
def store(tmp_path):
    return Market(tmp_path / "prices")


async def test_us_daily_only_supplies_a_pinned_subcent_reference(app, client):
    st = client.store
    codes = ["PRICE", "VOL", "VENUE", "MULTI", "DIFF", "FACTOR", "LIMIT"]
    raw = pd.DataFrame(
        {
            "ts_code": codes,
            "trade_date": DAY,
            "vol": 10,
            "close": [0, 0, 0, 0, 2, 0, 0],
            "open": 0,
            "high": 2,
            "low": 0,
        }
    )
    adj = raw.assign(exchange="NAS", adj_factor=1.0)
    adj.loc[1, "vol"] = 11
    factors = pd.DataFrame(
        {
            "ts_code": codes,
            "trade_date": DAY,
            "exchange": "NAS",
            "close_price": [0.0049, 0.001, 0.001, 0.001, 3.0, 0.001, 0.005],
            "cum_adjfactor": 1.0,
        }
    )
    factors.loc[2, "exchange"] = "NYS"
    factors.loc[5, "cum_adjfactor"] = 2.0
    factors = pd.concat([factors, factors.iloc[[3]].assign(exchange="NYS")], ignore_index=True)
    before = st.publish("us_daily", DAY, raw)
    st.publish("us_daily_adj", DAY, adj)
    st.publish("us_adjfactor", DAY, factors)
    st.publish("us_etf_daily", DAY, raw.iloc[[4]])
    args = {"dataset": "us_daily", "partition": DAY, "view": "quality"}
    answer = (await app.call("tushare_read", **args)).answer
    results = {r["ts_code"]: r for r in answer["rows"]}
    assert results["PRICE"]["reference_close"] == 0.0049
    assert results["PRICE"]["close"] == 0
    assert results["PRICE"]["reference_observed_at"]
    assert all(results[c]["reference_close"] is None for c in codes[1:])
    assert results["DIFF"]["quality_flags"] == ["cross_table_close"]
    quality = answer["partition"]["quality"]
    assert quality["references"] == quality["cross_table_close"] == 1
    early = (await app.call("tushare_read", **args, reference_as_of="2023-01-01T10:00:00+08:00")).answer
    assert all(
        r["reference_close"] is None and "cross_table_close" not in r["quality_flags"] for r in early["rows"]
    )
    report = audit_day(st, DAY, "us")
    assert report["counts"]["cross_table_close"] == 1
    assert report["price_quality"]["us_daily"]["zero_close"] == 6
    assert st.info("us_daily", DAY)["revision"] == before["revision"]


async def test_hk_close_advisory_requires_a_matching_reference_and_valid_open(app, client):
    st = client.store
    raw = pd.DataFrame(
        {
            "ts_code": ["A.HK", "B.HK", "C.HK"],
            "trade_date": DAY,
            "vol": 50,
            "close": 1.11,
            "open": [1.0, 1.11, 1.0],
            "high": 1.0,
            "low": 0.99,
        }
    )
    st.publish("hk_daily", DAY, raw)
    st.publish("hk_daily_adj", DAY, raw)
    st.publish("hk_adjfactor", DAY, raw.assign(close_price=[1.11, 1.11, 1.12]))
    args = {"dataset": "hk_daily", "partition": DAY}
    result = (await app.call("tushare_read", **args, view="quality")).answer
    assert [r["close_range_advisory"] for r in result["rows"]] == [True, False, False]
    assert not (await app.call("tushare_coverage", **args)).answer["complete"]
    report = audit_day(st, DAY, "hk")
    assert report["price_quality"]["hk_daily"]["advisory"] == 1
    assert report["price_quality"]["hk_daily"]["flagged"] == 3
    st.publish("hk_daily", DAY, raw.head(1))
    assert (await app.call("tushare_coverage", **args)).answer["complete"]


@pytest.mark.parametrize("freq", ["1min", "5min", "15min"])
def test_four_fund_tails_require_the_exact_native_checkpoints(store, freq):
    cases = {code: r for code, r in REVIEWED.items() if r.at_1448}
    assert len(cases) == 4
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": list(cases)}))
    daily = pd.DataFrame(
        [r.daily for r in cases.values()],
        columns=["pre_close", "open", "high", "low", "close", "vol", "amount"],
    )
    daily = daily.assign(ts_code=list(cases), trade_date=TAIL_DAY)
    store.publish("fund_daily", TAIL_DAY, daily)
    tomorrow = daily.assign(trade_date=TAIL_NEXT, pre_close=[r.final.close for r in cases.values()])
    store.publish("fund_daily", TAIL_NEXT, tomorrow)
    details = {}
    codes, _, volumes = minute_requirements(store, "a_etf", TAIL_DAY, freq, details)
    exceptions = details["volume_exceptions"]
    assert set(exceptions) == set(cases) == set(codes)
    frames = []
    for code, r in cases.items():
        rows = pd.DataFrame(
            {
                "ts_code": code,
                "freq": freq,
                "trade_time": sorted(grid(TAIL_DAY, freq)),
                "open": 1.0,
                "high": 2.0,
                "low": 0.5,
                "close": 1.0,
                "amount": 0.0,
                "vol": 0,
            }
        )
        points = {"14:45": r.at_1445}
        if freq == "1min":
            assert r.at_1448 is not None
            points["14:48"] = r.at_1448
        points["15:00"] = r.final
        previous, amount = 0, 0
        for stamp, point in points.items():
            index = rows.trade_time.str.endswith(stamp + ":00")
            value = point.amount - (0.01 if code == "166025.SZ" and freq == "5min" else 0)
            rows.loc[index, ["vol", "amount", "close"]] = [
                point.units - previous,
                value - amount,
                point.close,
            ]
            previous, amount = point.units, value
        frames.append(rows)
    data = pd.concat(frames, ignore_index=True)
    assert not minute_gaps(data, TAIL_DAY, freq, codes, volumes, exceptions)
    stamp = "14:48:00" if freq == "1min" else "14:45:00"
    data.loc[(data.ts_code == "166024.SZ") & data.trade_time.str.endswith(stamp), "close"] = 1.01
    assert minute_gaps(data, TAIL_DAY, freq, codes, volumes, exceptions) == ["166024.SZ"]
    tomorrow.loc[tomorrow.ts_code == "169106.SZ", "pre_close"] = 1.01
    store.publish("fund_daily", TAIL_NEXT, tomorrow)
    updated = {}
    minute_requirements(store, "a_etf", TAIL_DAY, freq, updated)
    assert set(updated["volume_exceptions"]) == set(codes) - {"169106.SZ"}
    assert updated["expected_volume"]["169106.SZ"] == 8024608


def test_recovered_open_keeps_the_original_gap_visible(store):
    code = "000001.SZ"
    quote = pd.DataFrame(
        {
            "ts_code": [code],
            "trade_date": DAY,
            "vol": 100,
            "pre_close": 1.0,
            "up_limit": 1.1,
            "down_limit": 0.9,
        }
    )
    for name in ("daily", "stk_auction", "stk_premarket"):
        store.publish(name, DAY, quote)
    store.publish("suspend_d", DAY, quote.assign(suspend_type="R"))
    store.publish("stock_basic", "static", quote[["ts_code"]].assign(list_status="L", list_date="20000101"))
    atomic(store.state("rt_min", DAY) / "universe.json", [code])
    assert audit_day(store, DAY, "premarket")["status"] == "incomplete"
    day = datetime.strptime(DAY, "%Y%m%d").date()
    store.publish(
        "rt_min_daily_1100", DAY, quote.assign(trade_time=f"{day} 09:30:00", slot="0930", amount=100.0)
    )
    r = audit_day(store, DAY, "premarket")
    assert r["status"] == "review", r["issues"]
    assert r["counts"] == {"recovered_open": 1}
    assert "rt_min_0930" not in r["quality"]["sources"]
    assert r["partitions"]["rt_min_0930"]["repaired_rows"] == 1
    atomic(store.state("rt_min", DAY) / "universe.json", [code, "000002.SZ"])
    assert audit_day(store, DAY, "premarket")["status"] == "incomplete"


def test_retroactive_membership_never_changes_the_frozen_universe(store):
    roster = store.state("rt_etf_min", DAY) / "universe.json"
    atomic(roster, ["A.SZ"])
    old = roster.read_bytes()
    quotes = pd.DataFrame({"ts_code": ["A.SZ", "B.SZ", "C.SZ"], "trade_date": DAY, "vol": [100, 23, 0]})
    store.publish("fund_daily", DAY, quotes)
    store.publish("etf_basic", "static", quotes)
    report = fund_roster_review(store, [DAY])
    assert report["sessions"][DAY]["outside_live_roster"] == ["B.SZ"]
    assert roster.read_bytes() == old


def test_holiday_refresh_only_checks_two_unpublished_tables(store):
    now = datetime(2027, 1, 1, 16, tzinfo=SHANGHAI)
    store.publish(
        "trade_cal",
        "static",
        pd.DataFrame({"cal_date": ["20261231", "20270101", "20270102"], "is_open": [1, 0, 0]}),
    )

    def plan(t):
        return list(
            schedule.plan(
                store,
                ["daily", "etf_share_size", "margin_detail"],
                t,
                window="close",
                day=None,
                count=7,
                params={},
            )
        )

    assert not plan(now.replace(hour=17))
    assert plan(now) == [("margin_detail", "20261231", {}), ("etf_share_size", "20261231", {})]
    store.publish("etf_share_size", "20261231", pd.DataFrame({"ts_code": ["A.SZ"]}))
    assert plan(now) == [("margin_detail", "20261231", {})]
    assert schedule.publication_retry(store, "margin_detail", "close", "20261231", now) == now.replace(day=2)
