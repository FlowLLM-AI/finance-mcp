"""Post-close checks on synthetic local partitions only."""

from datetime import datetime

import pandas as pd
import polars as pl
import pytest

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, read
from finance_mcp.plugins.finance.data.tushare import Market
from finance_mcp.plugins.finance.data.tushare.audit.checks import US_TABLES, live_minutes
from finance_mcp.plugins.finance.data.tushare.audit.reports import finish_run, save_report
from finance_mcp.plugins.finance.data.tushare.audit.runner import audit_day, run
from finance_mcp.plugins.finance.data.tushare.quality.intraday import daily_units
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid, slots
from finance_mcp.plugins.finance.data.tushare.store import digest

DAY = "20170330"


@pytest.fixture
def store(tmp_path):
    return Market(tmp_path / "data")


def test_minute_amount_published_as_float_and_projection_preserved(store):
    names = ["rt_min_1459", "rt_min_1500"]
    for name, amount in zip(names, (1, 1.25), strict=True):
        store.publish(name, DAY, pd.DataFrame({"ts_code": ["A"], "amount": [amount]}))
    path = store.file(names[0], DAY)
    revision = digest(path)
    snap = store.snapshot(names, DAY, DAY)
    bars = pl.concat([snap.table(k, DAY) for k in names])
    assert bars["amount"].dtype == pl.Float64
    assert bars["amount"].to_list() == [1.0, 1.25]
    assert snap.table(names[0], DAY, columns=["ts_code"]).columns == ["ts_code"]
    assert pl.read_parquet(path)["amount"].dtype == pl.Float64
    assert digest(path) == revision
    original = pd.DataFrame({"amount": [2**53 + 1]})
    store.publish("daily", DAY, original)
    assert pl.read_parquet(store.file("daily", DAY))["amount"].item() == 2**53 + 1
    for name in ["rt_etf_min_daily_1505", "stk_mins_1min", "etf_mins_15min"]:
        with pytest.raises(ValueError, match="exact Float64"):
            store.publish(name, DAY, original)
        assert store.info(name, DAY) is None


def test_large_daily_lots_convert_to_exact_shares():
    frame = pl.DataFrame({"ts_code": ["A"], "trade_date": [DAY], "vol": [168666721.80]})
    assert daily_units(frame, DAY, {"A"}, {}) == {"A": 16866672180}


def test_us_conflicts_complements_duplicates_and_exchange(store):
    for name in US_TABLES:
        if name == "us_daily":
            rows = pd.DataFrame(
                {
                    "ts_code": list("AABBCC"),
                    "trade_date": DAY,
                    "pb": [1, 2, None, 2, 7, 7],
                    "close": [1, 1, 3, None, 8, 8],
                }
            )
            store.publish(name, DAY, rows, status="conflicted")
        elif name == "us_adjfactor":
            store.publish(
                name, DAY, pd.DataFrame({"ts_code": "A", "trade_date": DAY, "exchange": ["X", "Y"]})
            )
        else:
            store.publish(name, DAY, pd.DataFrame({"ts_code": ["A"], "trade_date": DAY}))
    result = audit_day(store, DAY, "us")
    assert result["status"] == "review"
    assert result["counts"] == {"us_conflict": 1, "us_complementary": 1, "us_duplicate": 1}
    by_code = {row["ts_code"]: row for row in result["issues"]}
    assert by_code["A"]["conflicting_fields"] == ["pb"]
    assert by_code["B"]["conflicting_fields"] == []
    assert by_code["B"]["values"]["close"] == [3, None]
    assert by_code["C"]["fields"] == []
    assert store.info("us_daily", DAY)["status"] == "conflicted"
    store.publish("us_daily", DAY, pd.DataFrame({"ts_code": ["B", "C"], "trade_date": DAY}))
    missing = audit_day(store, DAY, "us", previous=result["issues"])
    assert missing["status"] == "incomplete"
    assert missing["counts"] == {"us_missing_key": 1}
    assert missing["issues"][0]["ts_code"] == "A"
    store.file("us_daily", DAY).unlink()
    assert audit_day(store, DAY, "us")["status"] == "incomplete"


def test_premarket_excludes_halts_but_includes_resumptions_and_listings(store):
    store.publish(
        "stock_basic",
        "static",
        pd.DataFrame(
            {
                "ts_code": ["A", "IPO", "HALT", "RESUME"],
                "list_date": ["20160101", DAY, "20160101", "20160101"],
                "list_status": "L",
            }
        ),
    )
    store.publish("suspend_d", DAY, pd.DataFrame({"ts_code": ["HALT", "RESUME"], "suspend_type": ["S", "R"]}))
    for name in ("daily", "stk_auction", "rt_min_0930"):
        store.publish(
            name,
            DAY,
            pd.DataFrame(
                {
                    "ts_code": ["IPO", "RESUME"],
                    "trade_date": DAY,
                    "trade_time": "2017-03-30 09:30:00",
                    "vol": 10,
                }
            ),
        )
    store.publish(
        "stk_premarket",
        DAY,
        pd.DataFrame(
            {"ts_code": ["A"], "trade_date": DAY, "pre_close": None, "up_limit": 11, "down_limit": 9}
        ),
    )
    result = audit_day(store, DAY, "premarket")
    assert result["counts"] == {"premarket_missing": 2, "premarket_fields": 1}
    assert result["quality"]["suspended"] == ["HALT"]
    by_code = {row["ts_code"]: row for row in result["issues"]}
    assert by_code["IPO"]["reasons"] == ["listing_day_missing", "traded_missing"]
    assert by_code["RESUME"]["reasons"] == ["resumed_missing", "traded_missing"]
    assert by_code["A"]["fields"] == ["pre_close"]


def test_live_feed_wins_over_repair_and_missing_slot_is_detected(store):
    symbol = "000001.SZ"
    atomic(store.state("rt_min", DAY) / "universe.json", [symbol])
    store.publish("daily", DAY, pd.DataFrame({"ts_code": [symbol], "trade_date": DAY, "vol": 2.41}))
    bars = pd.DataFrame(
        {
            "ts_code": symbol,
            "slot": slots(1),
            "trade_time": sorted(grid(DAY, "1min")),
            "freq": "1min",
            "open": 10,
            "high": 10,
            "low": 10,
            "close": 10,
            "vol": 1,
            "amount": 10,
        }
    )
    store.publish("rt_min_0930", DAY, bars.head(1))
    bars["amount"] = bars.amount.astype(float)
    bars.loc[0, "vol"] = 99
    store.publish("rt_min_daily_1505", DAY, bars)
    report = {"issues": [], "partitions": {}, "revisions": {}}
    live_minutes(store, DAY, "rt_min", report)
    assert report["issues"] == []
    assert report["partitions"]["rt_min"]["amount_types"] == {
        "Float64": ["rt_min_0930", "rt_min_daily_1505"],
    }
    store.publish("rt_min_daily_1505", DAY, bars.iloc[:-1])
    live_minutes(store, DAY, "rt_min", report)
    assert report["issues"][0]["missing"] == ["1500"]
    store.publish("rt_min_0930", DAY, bars.head(1).assign(slot="0931"))
    with pytest.raises(ValueError, match="Unexpected slot"):
        live_minutes(store, DAY, "rt_min", report)


def test_history_tracks_fields_and_never_resolves_unchecked_sessions(tmp_path):
    def record(run_id, status, fields):
        issues = (
            [
                {
                    "kind": "us_conflict",
                    "dataset": "us_daily",
                    "ts_code": "A",
                    "fields": fields,
                    "conflicting_fields": fields,
                }
            ]
            if fields
            else []
        )
        report = {
            "day": DAY,
            "status": status,
            "issues": issues,
            "checked_at": run_id,
            "turnover_reasons": {},
            "counts": {"us_conflict": 1} if issues else {},
        }
        item = save_report(tmp_path, "us", report, run_id)
        finish_run(tmp_path, {"sessions": [item]}, run_id, False)
        return report

    first = record("one", "review", ["close"])
    assert first["changes"]["new"] == 1
    second = record("two", "review", ["vol"])
    assert second["changes"]["ongoing"] == 1
    assert second["issues"][0]["added_fields"] == ["vol"]
    assert second["issues"][0]["removed_fields"] == ["close"]
    assert read(tmp_path / "runs" / "one" / "us" / f"{DAY}.json") == first
    incomplete = record("three", "incomplete", [])
    assert incomplete["changes"]["unverified"] == 1
    assert not incomplete["resolved"]
    finish_run(tmp_path, {"sessions": []}, "holiday", True)
    assert f"us/{DAY}" in (read(tmp_path / "outstanding.json") or {})
    resolved = record("four", "ok", [])
    assert resolved["changes"]["resolved"] == 1
    assert resolved["resolved"][0]["change"] == "resolved"
    assert read(tmp_path / "outstanding.json") == {}


def test_us_friday_checked_on_saturday_even_when_china_is_closed(store, tmp_path):
    now = datetime(2017, 4, 1, 22, 40, tzinfo=SHANGHAI)
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": ["20170401"], "is_open": [0]}))
    days = pd.date_range("2017-03-23", "2017-03-31")
    store.publish(
        "us_tradecal",
        "static",
        pd.DataFrame({"cal_date": days.strftime("%Y%m%d"), "is_open": [int(d.weekday() < 5) for d in days]}),
    )
    output = tmp_path / "reports"
    res = run(store, output, now, full=True)
    assert [x["day"] for x in res["sessions"]] == [
        "20170331",
        "20170330",
        "20170329",
        "20170328",
        "20170327",
        "20170324",
        "20170323",
    ]
    assert {x["scope"] for x in res["sessions"]} == {"us"}
    assert res["status"] == "incomplete"
    single = run(store, output, now, DAY, full=True)
    assert [x["scope"] for x in single["sessions"]] == ["minutes", "premarket", "live", "us"]
    assert read(output / "latest.json") == res


def test_us_refreshes_surface_rejected_and_retained_rows_and_clear_on_success(store, tmp_path):
    now = datetime(2017, 4, 1, 22, 40, tzinfo=SHANGHAI)
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": ["20170401"], "is_open": [0]}))
    store.publish("us_tradecal", "static", pd.DataFrame({"cal_date": ["20170331"], "is_open": [0]}))

    def audit():
        return run(store, tmp_path / "reports", now, full=True)

    def observe(**result):
        store.observe(now.isoformat(), result)

    observe(dataset="us_basic", day="20170401", error="missing keys")
    observe(dataset="us_basic", day="static-aabbddeeff001122", revision="custom")
    observe(dataset="us_fina_indicator", day="20170331", ts_code="AAA", error="truncated")
    observe(
        dataset="us_fina_indicator", day="BBB", revision="new", retained_keys=[{"notice_date": "20160101"}]
    )
    res = audit()
    assert res["status"] == "incomplete"
    assert res["us_refreshes"]["failed"] == 2
    assert res["us_refreshes"]["retained_keys"] == 1
    observe(dataset="us_basic", day="static", revision="new")
    observe(dataset="us_fina_indicator", day="AAA", revision="new")
    assert audit()["status"] == "review"
    observe(dataset="us_fina_indicator", day="BBB", revision="new")
    assert "us_refreshes" not in audit()
