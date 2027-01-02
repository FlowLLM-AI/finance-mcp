"""Verify evidence for ticker withdrawals and fiscal label revisions."""

from datetime import datetime

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.data.tushare.audit.checks import us_refreshes
from finance_mcp.plugins.finance.data.tushare.quality.partition import complete

NOW = datetime(2026, 12, 29, 20, 30, tzinfo=SHANGHAI)
START = NOW.isoformat()
PRIOR, DAY = "20261224", "20261228"


def directory(codes, names):
    return pd.DataFrame(
        {
            "ts_code": codes,
            "classify": "EQ",
            "name": names,
            "list_date": ["20010101", None, "20210430", "20140321", "20210927"],
            "delist_date": None,
        }
    )


@pytest.fixture
def directory_store(tmp_path):
    store = Market(tmp_path)
    original = directory(["KEEP", "U1", "A", "B", "C"], ["First", "Undated", "Before", "Original", "Third"])
    incoming = directory(["KEEP", "U2", "X", "Y", "Z"], ["First", "Undated", "After", "Renamed", "Third"])
    store.publish("us_basic", "static", original, started=START)
    store.publish(
        "us_tradecal", "static", pd.DataFrame({"cal_date": [PRIOR, "20261225", DAY], "is_open": [1, 0, 1]})
    )
    for day, codes in [(PRIOR, ["A", "B"]), (DAY, ["X", "A", "Y"])]:
        store.publish(
            "us_daily",
            day,
            pd.DataFrame(
                {
                    "ts_code": codes,
                    "trade_date": day,
                    "open": 2.1,
                    "high": 2.2,
                    "low": 1.9,
                    "close": 2.0,
                    "vol": 142,
                    "amount": 284.0,
                    "pre_close": 2.0,
                }
            ),
        )
    return store, incoming


def test_directory_marks_possible_changes_without_merging_histories(directory_store):
    store, fresh = directory_store
    result = store.publish("us_basic", "static", fresh, full_refresh=True, started=START)
    assert not complete(result)
    assert {r["from"]: (r["to"], r["evidence"]) for r in result["symbol_changes"]} == {
        "U1": ("U2", "same_name"),
        "A": ("X", "same_quote"),
        "B": ("Y", "previous_close"),
        "C": ("Z", "same_name"),
    }
    assert len(result["retained_keys"]) == 4
    assert result["rows"] == 9
    raw = pd.read_parquet(store.file("us_basic"))
    assert raw.delist_date.isna().all()
    assert raw.ts_code.nunique() == 9
    store.observe(START, result)
    assert us_refreshes(store, NOW)["partitions"][0]["symbol_changes"] == result["symbol_changes"]
    # An identical refresh must still expose the provisional status.
    again = store.publish("us_basic", "static", fresh, full_refresh=True, started=START)
    assert again["symbol_changes"] == result["symbol_changes"]
    assert not again["changed"]
    restored = store.publish("us_basic", "static", raw, full_refresh=True, started=START)
    assert complete(restored)
    assert "symbol_changes" not in restored


@pytest.mark.parametrize(
    "reason", ["date", "classify", "ambiguous", "conflict", "volume", "price", "missing"]
)
def test_weak_or_ambiguous_directory_match_keeps_the_prior_revision(directory_store, reason):
    store, fresh = directory_store
    before = store.info("us_basic")
    if reason == "date":
        fresh.loc[2, "list_date"] = "20210429"
    elif reason == "classify":
        fresh.loc[4, "classify"] = "W"
    elif reason == "ambiguous":
        fresh = pd.concat([fresh, fresh.iloc[[2]].assign(ts_code="X2")], ignore_index=True)
    elif reason == "missing":
        store.file("us_tradecal").unlink()
    else:
        daily = pd.read_parquet(store.file("us_daily", DAY))
        if reason == "conflict":
            daily = pd.concat([daily, daily.iloc[[0]].assign(close=3)], ignore_index=True)
        elif reason == "volume":
            daily.loc[0, "vol"] = 143
        else:
            daily.loc[2, "pre_close"] = 1.99
        store.publish("us_daily", DAY, daily)
    with pytest.raises(
        ValueError, match=r"previously published static keys|Corrupt or unavailable partition"
    ):
        store.publish("us_basic", "static", fresh, full_refresh=True, started=START)
    assert store.info("us_basic") == before


@pytest.fixture
def financial(tmp_path):
    store = Market(tmp_path)
    old = pd.DataFrame(
        {
            "ts_code": "LZB",
            "end_date": ["20250725", "20251025", "20260125", "20260425"],
            "report_type": ["2025/Q1", "2025/Q6", "2025/Q9", "2025/FY"],
            "date_type": ["Q", "H", "T", "Y"],
            "notice_date": ["20250818", "20251118", "20260218", "20260616"],
            "eps": [1.1, 1.2, 1.3, 1.4],
        }
    )
    store.publish("us_fina_indicator", "LZB", old, started=START)
    new_row = old.iloc[[0]].assign(end_date="20260725", report_type="2027/Q1", notice_date="20260818")
    fresh = old.assign(report_type=old.report_type.str.replace("2025/", "2026/"))
    return store, old, pd.concat([fresh, new_row], ignore_index=True)


def test_fiscal_shift_archives_original_and_does_not_duplicate_periods(financial):
    store, old, fresh = financial
    name = "us_fina_indicator"
    revision = store.info(name, "LZB")["revision"]
    info = store.publish(name, "LZB", fresh, full_refresh=True, started=START)
    assert info["fiscal_year_revision"] == {"previous_revision": revision, "shift": 1, "periods": 4}
    assert info["rows"] == 5
    assert complete(info)
    store.observe(START, info)
    same = store.publish(name, "LZB", fresh, full_refresh=True, started=START)
    assert same["fiscal_year_revision"] == info["fiscal_year_revision"]
    assert not same["changed"]
    store.observe(START, same)
    assert us_refreshes(store, NOW)["partitions"][0]["fiscal_year_revision"]["periods"] == 4
    for eps in (3.0, 4.0):
        store.publish(name, "LZB", fresh.assign(eps=eps), full_refresh=True, started=START)
    pd.testing.assert_frame_equal(pd.read_parquet(store.resolve(name, "LZB", revision)), old)


@pytest.mark.parametrize(
    "reason", ["lost", "partial", "different", "notice", "suffix", "duplicated", "blank"]
)
def test_mixed_or_incomplete_fiscal_revisions_fail_closed(financial, reason):
    store, _, fresh = financial
    name = "us_fina_indicator"
    before = store.info(name, "LZB")
    if reason == "lost":
        fresh = fresh.iloc[1:]
    elif reason == "partial":
        fresh.loc[0, "report_type"] = "2025/Q1"
    elif reason == "different":
        fresh.loc[1, "report_type"] = "2027/Q6"
    elif reason == "notice":
        fresh.loc[0, "notice_date"] = "20250820"
    elif reason == "suffix":
        fresh.loc[0, "report_type"] = "2026/Q9"
    elif reason == "duplicated":
        fresh = pd.concat([fresh, fresh.iloc[[0]]])
    else:
        fresh.loc[1, "date_type"] = None
    with pytest.raises(ValueError, match="previously published financial keys"):
        store.publish(name, "LZB", fresh, full_refresh=True, started=START)
    assert store.info(name, "LZB") == before


def comparative_filing(fresh):
    # The provider returned the prior Q6 with the following Q6 announcement.
    new = fresh.iloc[[1]].assign(end_date="20261024", report_type="2027/Q6", notice_date="20261117")
    fresh = fresh.copy()
    fresh.loc[1, "notice_date"] = "20261117"
    return pd.concat([fresh, new], ignore_index=True)


def test_fiscal_shift_with_comparative_notice_preserves_both_versions(financial):
    store, old, fresh = financial
    name = "us_fina_indicator"
    before = store.info(name, "LZB")
    candidate = comparative_filing(fresh).iloc[::-1]
    store.observe(START, {"dataset": name, "ts_code": "LZB", "day": "20261228", "error": "missing"})
    info = store.publish(name, "LZB", candidate, full_refresh=True, started=START, cutoff="20261228")
    assert complete(info)
    assert info["rows"] == len(old) + 2
    assert info["fiscal_year_revision"] == {
        "previous_revision": before["revision"],
        "periods": 4,
        "shift": 1,
        "notice_revision": {
            "end_date": "20251025",
            "previous_notice_date": "20251118",
            "notice_date": "20261117",
            "related_end_date": "20261024",
        },
    }
    store.observe(START, info)
    same = store.publish(name, "LZB", candidate, full_refresh=True, started=START, cutoff="20261228")
    assert not same["changed"]
    assert same["fiscal_year_revision"] == info["fiscal_year_revision"]
    store.observe(START, same)
    audit = us_refreshes(store, NOW)
    assert audit["failed"] == 0
    assert audit["partitions"][0]["fiscal_year_revision"] == info["fiscal_year_revision"]
    pd.testing.assert_frame_equal(pd.read_parquet(store.file(name, "LZB")), candidate.reset_index(drop=True))
    pd.testing.assert_frame_equal(pd.read_parquet(store.resolve(name, "LZB", before["revision"])), old)


@pytest.mark.parametrize(
    "reason",
    [
        "wrong_date",
        "integer_date",
        "other_type",
        "other_suffix",
        "wrong_year",
        "early",
        "future",
        "two_changes",
        "changed_value",
        "lost_value",
        "ambiguous",
        "unrelated_notice",
        "no_extension",
    ],
)
def test_notice_shift_requires_independent_evidence_and_unchanged_history(financial, reason):
    store, _, fresh = financial
    name = "us_fina_indicator"
    before = store.info(name, "LZB")
    candidate = comparative_filing(fresh)
    cutoff = "20261228"
    if reason == "wrong_date":
        candidate.loc[5, "notice_date"] = "20261118"
    elif reason == "integer_date":
        candidate["notice_date"] = candidate.notice_date.astype(int)
    elif reason == "other_type":
        candidate.loc[5, "date_type"] = "T"
    elif reason == "other_suffix":
        candidate.loc[5, "report_type"] = "2027/Q9"
    elif reason == "wrong_year":
        candidate.loc[5, "report_type"] = "2028/Q6"
    elif reason == "early":
        candidate.loc[[1, 5], "notice_date"] = "20261023"
    elif reason == "future":
        cutoff = "20261116"
    elif reason == "two_changes":
        candidate.loc[0, "notice_date"] = "20260818"
    elif reason == "changed_value":
        candidate.loc[0, "eps"] = 1.100001
    elif reason == "lost_value":
        candidate.loc[1, "eps"] = None
    elif reason == "ambiguous":
        candidate.loc[4, "notice_date"] = "20261117"
    elif reason == "unrelated_notice":
        candidate.loc[1, "notice_date"] = "20260818"
    else:
        candidate = candidate.iloc[:4]
    with pytest.raises(ValueError, match="previously published financial keys"):
        store.publish(name, "LZB", candidate, full_refresh=True, started=START, cutoff=cutoff)
    assert store.info(name, "LZB") == before
    assert not (store.state(name, "LZB") / "repairs").exists()
