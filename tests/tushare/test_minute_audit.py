"""Regression checks for the offline minute inspection. No live clients or credentials."""

import json
from datetime import datetime

import pandas as pd
import pytest

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.data.tushare import Market
from finance_mcp.plugins.finance.data.tushare.audit.runner import _turnover_overlap, audit_day, run
from finance_mcp.plugins.finance.data.tushare.quality.intraday import compare_intervals
from finance_mcp.plugins.finance.data.tushare.quality.minutes import grid
from finance_mcp.plugins.finance.data.tushare.store import digest

DAY = "20170330"
NOW = datetime(2017, 3, 30, 22, 40, tzinfo=SHANGHAI)


def populate(store, day=DAY):
    for kind, code, symbol in (("stk", "601360.SH", "601313.SH"), ("etf", "510300.SH", "510300.SH")):
        daily = pd.DataFrame(
            [
                {
                    "ts_code": code,
                    "trade_date": day,
                    "vol": 241.0,
                    "open": 10.0,
                    "high": 10.0,
                    "low": 10.0,
                    "close": 10.0,
                    "amount": 241.0,
                }
            ]
        )
        if kind == "etf":
            store.publish("etf_basic", "static", daily[["ts_code"]])
        store.publish("daily" if kind == "stk" else "fund_daily", day, daily)
        for step in [1, 5, 15]:
            freq = f"{step}min"
            t = sorted(grid(day, freq))
            bars = pd.DataFrame(
                {
                    "ts_code": symbol,
                    "trade_time": t,
                    "freq": freq,
                    "open": 10.0,
                    "close": 10.0,
                    "high": 10.0,
                    "low": 10.0,
                    "vol": [100.0] + [100.0 * step] * (len(t) - 1),
                }
            )
            bars["amount"] = bars.vol * 10
            store.publish(f"{kind}_mins_{freq}", day, bars.iloc[::-1])


@pytest.fixture
def store(tmp_path):
    store = Market(tmp_path / "data")
    populate(store)
    return store


def test_inspection_is_read_only_and_resolves_dated_codes(store):
    def hashes():
        return {p: digest(p) for p in store.root.rglob("*") if p.is_file()}

    before = hashes()
    r = audit_day(store, DAY)
    assert r["status"] == "ok"
    assert r["issues"] == []
    assert r["rosters"]["stk"]["aliases"] == {"601360.SH": "601313.SH"}
    assert len(r["revisions"]) == 9
    assert len(r["partitions"]) == 6
    assert hashes() == before


def test_shift_across_lunch_and_turnover_with_equal_daily_volume(store):
    name = "etf_mins_15min"
    frame = pd.read_parquet(store.file(name, DAY)).sort_values("trade_time").reset_index(drop=True)
    frame.loc[[8, 9], "vol"] = [0, 3000]
    frame["amount"] = frame.vol * 10
    frame.loc[16, "amount"] += 20000
    store.publish(name, DAY, frame)
    result = audit_day(store, DAY)
    assert result["status"] == "review"
    assert result["turnover_reasons"] == {"over_10k": 1, "relative": 1}
    assert result["counts"] == {"interval_volume": 4, "turnover": 1}
    shifts = [i for i in result["issues"] if i["kind"] == "interval_volume"]
    assert {i["trade_time"][11:16] for i in shifts} == {"11:30", "13:15"}
    assert all(i["ts_code"] == "510300.SH" for i in shifts)
    warning = next(i for i in result["issues"] if i["kind"] == "turnover")
    assert warning["outside"] == warning["session_amount_delta"] == 20000
    assert warning["direction"] == "above"
    assert warning["flat_price"]
    assert warning["session_volume_delta"] == 0
    assert warning["implied_price"] > warning["high"]
    assert result["turnover_summary"]["groups"] == 1
    assert result["turnover_summary"]["rows"] == (241 + 49 + 17) * 2


def test_holes_duplicates_invalid_codes_and_pending_refresh(store):
    name = "stk_mins_1min"
    frame = pd.read_parquet(store.file(name, DAY)).reset_index(drop=True)
    frame.loc[0, "trade_time"] = frame.loc[1, "trade_time"]
    store.publish(name, DAY, frame)
    store.publish("stk_mins_5min", DAY, frame.assign(ts_code="000001.SZ"))
    marker = store.checked(".pending", DAY, "stk_mins")
    marker.parent.mkdir(parents=True)
    marker.touch()
    result = audit_day(store, DAY)
    assert result["status"] == "incomplete"
    assert result["counts"] == {"invalid_grid": 1, "unexpected_code": 1, "missing_code": 1, "pending": 2}
    bad = next(i for i in result["issues"] if i["kind"] == "invalid_grid")
    assert bad["missing"] == ["2017-03-30 15:00:00"]
    assert bad["duplicate"] == ["2017-03-30 14:59:00"]
    assert marker.exists()


def test_corrupt_and_absent_partitions_do_not_skip_other_checks(store):
    store.file("stk_mins_15min", DAY).write_bytes(b"broken")
    store.file("etf_mins_1min", DAY).unlink()
    frame = pd.read_parquet(store.file("etf_mins_5min", DAY))
    store.publish("etf_mins_5min", DAY, frame.assign(vol=frame.vol * 100, amount=frame.amount * 100))
    result = audit_day(store, DAY)
    assert result["status"] == "incomplete"
    assert result["counts"]["unavailable"] == 2
    assert result["counts"]["daily_volume"] == 1
    assert result["counts"]["interval_volume"] == 17


def test_scheduled_sessions_holiday_and_missing_calendar(store, tmp_path):
    output = tmp_path / "reports"
    assert run(store, output, NOW)["status"] == "incomplete"
    d = "20170328"
    populate(store, d)
    store.publish(
        "trade_cal", "static", pd.DataFrame({"cal_date": [d, "20170329", DAY], "is_open": [1, 0, 1]})
    )
    res = run(store, output, NOW)
    assert res["status"] == "ok"
    assert [x["day"] for x in res["sessions"]] == [DAY, d]
    assert json.loads((output / "latest.json").read_text()) == res
    assert json.loads((output / (d + ".json")).read_text())["status"] == "ok"
    assert run(store, output, NOW.replace(day=29))["status"] == "closed"
    run(store, output, NOW, DAY)
    assert json.loads((output / "latest.json").read_text())["status"] == "closed"
    with pytest.raises(ValueError, match="outside"):
        run(store, store.root / "reports", NOW, DAY)


def test_exchange_outage_when_all_frequencies_agree():
    bars = pd.DataFrame(
        [[0, 0, 50]] * 20, columns=["09:30", "09:45", "10:00"], index=[f"{i:06}.SZ" for i in range(20)]
    )
    issues = []
    compare_intervals({k: {5: bars, 15: bars} for k in (1, 5, 15)}, "stk", issues)
    assert len(issues) == 1
    assert issues[0]["kind"] == "mass_zero"
    assert issues[0]["trade_time"] == "09:45"


def test_one_to_five_detects_shifts_inside_fifteen_minutes(store):
    name = "stk_mins_5min"
    bars = pd.read_parquet(store.file(name, DAY)).sort_values("trade_time").reset_index(drop=True)
    bars.loc[[1, 2], "vol"] = [0, 1000]
    bars["amount"] = bars.vol * 10
    store.publish(name, DAY, bars)
    result = audit_day(store, DAY)
    assert result["counts"] == {"interval_volume": 2}
    assert all(i["minutes"] == [1, 5] for i in result["issues"])


def test_older_daily_reference_and_strict_volume_are_not_silently_accepted(store, monkeypatch):
    name = "stk_mins_5min"
    bars = pd.read_parquet(store.file(name, DAY)).reset_index(drop=True)
    bars.loc[0, "vol"] += 1
    store.publish(name, DAY, bars)
    from finance_mcp.plugins.finance.data.tushare.audit import runner as audit

    original = audit.compare_intervals

    def change(by_step, market, issues):
        if market == "stk":
            store.publish(name, DAY, bars.iloc[::-1])
        original(by_step, market, issues)

    monkeypatch.setattr(audit, "compare_intervals", change)
    r = audit_day(store, DAY)
    assert r["counts"] == {"changed_during_audit": 1, "strict_volume": 1}
    assert r["status"] == "incomplete"


def test_overlap_uses_only_matching_one_minute_warnings():
    row = {
        "kind": "turnover",
        "dataset": "stk_mins_1min",
        "ts_code": "A",
        "trade_time": "09:31",
        "low": 1,
        "high": 1,
        "vol": 200,
        "amount": 0,
    }
    history = {
        "status": "review",
        "issues": [row, row | {"ts_code": "B"}, row | {"dataset": "stk_mins_5min"}],
    }
    live_row = row | {"dataset": "rt_min"}
    live = {
        "status": "review",
        "issues": [live_row, live_row | {"ts_code": "B", "amount": 1}, live_row | {"ts_code": "C"}],
    }
    assert _turnover_overlap(history, live) == {
        "both": 2,
        "same_values": 1,
        "history_only": 0,
        "live_only": 1,
    }
    assert _turnover_overlap(history, live | {"status": "incomplete"}) is None


def test_live_comparison_separates_shifted_trades_from_daily_differences(store):
    from finance_mcp.core.files import atomic
    from finance_mcp.plugins.finance.data.tushare.quality.minutes import SLOTS

    for prefix, api in (("stk", "rt_min"), ("etf", "rt_etf_min")):
        frame = (
            pd.read_parquet(store.file(prefix + "_mins_1min", DAY))
            .sort_values("trade_time")
            .reset_index(drop=True)
        )
        frame["slot"] = SLOTS
        atomic(store.state(api, DAY) / "universe.json", frame.ts_code.unique().tolist())
        if prefix == "stk":
            frame.loc[[0, 1], "vol"] = [50, 150]
            frame.loc[[0, 1], "amount"] = [500, 1500]
        else:
            frame.loc[2, "amount"] += 0.02
        store.publish(api + "_daily_1505", DAY, frame)
    history = audit_day(store, DAY)
    live = audit_day(store, DAY, "live", history=history)
    assert live["counts"] == {"feed_daily_totals": 1}
    assert live["status"] == "review"
    assert live["issues"][0]["ts_code"] == "510300.SH"
    assert live["issues"][0]["cents_delta"] == -2
    comparison = live["feed_comparison"]
    assert comparison["rt_min"]["rows"] == 241
    assert comparison["rt_min"]["different_rows"]["vol"] == 2
    assert comparison["rt_min"]["daily_mismatches"] == 0
    assert comparison["rt_etf_min"]["daily_mismatches"] == 1

    name = "etf_mins_1min"
    invalid = history | {"partitions": {"stk_mins_1min": history["partitions"]["stk_mins_1min"]}}
    incomplete = audit_day(store, DAY, "live", history=invalid)
    assert incomplete["status"] == "incomplete"
    assert set(incomplete["feed_comparison"]) == {"rt_min"}

    store.publish(name, DAY, pd.read_parquet(store.file(name, DAY)).assign(revised=True))
    changed = audit_day(store, DAY, "live", history=history)
    assert changed["counts"] == {"changed_during_audit": 1}
    assert set(changed["feed_comparison"]) == {"rt_min"}

    history = audit_day(store, DAY)
    store.publish("etf_basic", "static", pd.DataFrame({"ts_code": ["510300.SH"], "date": DAY}))
    stale = audit_day(store, DAY, "live", history=history)
    assert stale["status"] == "incomplete"
    assert "rt_etf_min" not in stale["feed_comparison"]


def test_directory_status_disagreement_does_not_hide_fund_history(store):
    rows = pd.DataFrame({"ts_code": ["510300.SH"] * 2, "list_status": ["L", "P"]})
    meta = store.publish("etf_basic", "static", rows, status="conflicted")
    report = audit_day(store, DAY)
    assert report["revisions"]["etf_basic"] == meta["revision"]
    assert report["status"] == "ok"
    assert len(report["partitions"]) == 6
