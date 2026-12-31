"""A listing transition must not stop the rest of the live market."""

from datetime import datetime
from types import SimpleNamespace

import pandas as pd
import pytest

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import read
from finance_mcp.core.http import ProviderError
from finance_mcp.plugins.finance.data.tushare.collection import realtime
from finance_mcp.plugins.finance.data.tushare.quality.listings import resolve_listings
from finance_mcp.plugins.finance.data.tushare.query.views import classified

from .samples import CODE, DAY

IPO = "301698.SZ"
BEIJING = "920316.BJ"
OTHER = "600001.SH"


def pair(code):
    row = {"ts_code": code, "list_date": DAY, "name": "IPO", "symbol": code[:6]}
    return [dict(row, list_status="UN", cnspell="old"), dict(row, list_status="L", cnspell="new")]


@pytest.mark.parametrize(
    "change",
    [
        {"list_status": "D"},
        {"list_status": "L"},
        {"symbol": "123456"},
        {"fullname": "Different"},
        {"exchange": "SSE"},
        {"delist_date": DAY},
        {"list_date": "20240102"},
    ],
)
def test_ambiguous_identity_or_status_is_isolated(change):
    unlisted, listed = pair(IPO)
    good = pair(CODE)[1]
    rows, review = resolve_listings([unlisted | change, good, listed], DAY)
    assert rows == [good]
    assert review == {"listed_over_unlisted": [], "listing_conflicts": [IPO]}


def test_listing_day_and_order():
    rows = pair(IPO)
    for records in (rows, rows[::-1]):
        assert resolve_listings(records, "20240102")[0] == []
        assert resolve_listings(records, DAY)[0] == rows[1:]
        assert resolve_listings(records, "20240104")[0] == rows[1:]
    for value in (None, "20230229", "202312", ""):
        assert resolve_listings([dict(r, list_date=value) for r in rows], DAY)[1]["listing_conflicts"] == [
            IPO
        ]
    assert resolve_listings([*rows, rows[0]], DAY)[0] == []


def bar(code, minute):
    return {
        "ts_code": code,
        "trade_time": f"2024-01-03 09:{minute}:00",
        "open": 10,
        "high": 10,
        "low": 10,
        "close": 10,
        "vol": 0,
        "amount": 0,
    }


@pytest.mark.parametrize("ambiguous", [True, False])
async def test_scheduled_late_start_and_restart(app, client, monkeypatch, ambiguous):
    store = client.store
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [1]}))
    rows = [*pair(IPO), *pair(BEIJING), pair(CODE)[1], pair(OTHER)[0]]
    if ambiguous:
        rows.append(dict(pair(OTHER)[1], name="Other"))
    info = store.publish("stock_basic", "static", pd.DataFrame(rows), status="conflicted")
    now = datetime(2024, 1, 3, 9, 31, 3, tzinfo=SHANGHAI)
    monkeypatch.setattr(realtime, "datetime", SimpleNamespace(now=lambda tz: now))
    history = []

    async def quote(api, params, fields):
        if api == "rt_min":
            assert params["ts_code"] == f"{IPO},{CODE}"
            return pd.DataFrame([bar(c, now.minute) for c in (IPO, CODE)])
        assert api == "rt_min_daily"
        history.append(params["ts_code"])
        return pd.DataFrame([bar(params["ts_code"], 30)])

    monkeypatch.setattr(client, "query", quote)
    session = realtime.LiveSession(client, store, "a_stock", DAY)
    root = store.state("rt_min", DAY)
    check = await session.collect(now.replace(minute=0))
    assert check[0]["expected"] == 2
    assert not (root / "universe.json").exists()
    results = await session.collect(now)
    assert [r["rows"] for r in results] == [2, 2]
    assert history == [IPO, CODE]
    assert read(root / "universe.json") == [IPO, CODE]
    review = read(root / "listing-review.json")
    assert review is not None
    assert review["revision"] == info["revision"]
    assert review["listed_over_unlisted"] == [IPO]
    assert review["listing_conflicts"] == ([OTHER] if ambiguous else [])
    assert not store.info("rt_min_0930", DAY)
    args = {"dataset": "rt_min_0930", "partition": DAY, "view": "combined"}
    result = (await app.call("tushare_coverage", **args)).answer
    assert result["complete"] is not ambiguous
    assert result["partition"]["received"] == 2
    with pytest.raises(ValueError, match="Conflicting records"):
        store.snapshot(["stock_basic"])
    assert store.snapshot(["stock_basic"], allow_conflicts=True).table("stock_basic").height == len(rows)

    store.publish("stock_basic", "static", pd.DataFrame([pair(OTHER)[1]]))
    now = now.replace(minute=32)
    await realtime.LiveSession(client, store, "a_stock", DAY).collect(now)
    assert read(root / "listing-review.json") == review
    assert read(root / "universe.json") == [IPO, CODE]
    assert history == [IPO, CODE]


async def test_shared_listing_policy_keeps_quote_guards(app, client):
    store = client.store
    fund = "510300.SH"
    store.publish("stock_basic", "static", pd.DataFrame(pair(IPO)), status="conflicted")
    store.publish("etf_basic", "static", pd.DataFrame([pair(fund)[1]]))
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": [IPO], "price": [10]}))
    store.publish("etf_auction", DAY, pd.DataFrame({"ts_code": [fund], "price": [1]}))
    row = {"ts_code": IPO, "trade_date": DAY, "pre_close": 10, "up_limit": 11, "down_limit": 9}
    store.publish("stk_premarket", DAY, pd.DataFrame([row]))
    for dataset, view in (("stk_auction", "classified"), ("stk_premarket", "quality")):
        result = await app.call("tushare_coverage", dataset=dataset, partition=DAY, view=view)
        assert result.answer["complete"], result
        assert result.answer["partition"]["listed_over_unlisted"] == [IPO]
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": [IPO], "price": [11]}), status="conflicted")
    with pytest.raises(ValueError, match="Conflicting records"):
        classified(store, "stk_auction", DAY)


async def test_empty_reply_and_provider_failure_cannot_starve_later_symbols(client, monkeypatch):
    now = datetime(2024, 1, 3, 9, 31, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr(realtime, "datetime", SimpleNamespace(now=lambda tz: now))
    calls = []
    codes = [IPO, CODE, OTHER, "600002.SH"]

    async def quote(api, params, fields):
        nonlocal now
        code = params["ts_code"]
        calls.append(code)
        if code == IPO:
            now = now.replace(second=57)
            return pd.DataFrame()
        if code == OTHER:
            raise ProviderError("rejected", retryable=False)
        return pd.DataFrame([bar(code, 30)])

    monkeypatch.setattr(client, "query", quote)
    for _ in range(3):
        now = now.replace(second=2)
        session = realtime.LiveSession(client, client.store, "a_stock", DAY)
        await session.repair("rt", "0931", codes, now.replace(second=57))
    assert calls == [IPO, CODE, OTHER, codes[-1], IPO]
    assert read(client.store.state("rt_min_daily", DAY) / "gaps.json") == {"0930": [IPO, OTHER]}
    assert client.store.info("rt_min_daily_0931", DAY)["rows"] == 2


async def test_unresolved_listing_remains_visible_at_close(client):
    from finance_mcp.core.files import atomic
    from finance_mcp.plugins.finance.data.tushare.quality.minutes import SLOTS

    store = client.store
    atomic(store.state("rt_min", DAY) / "listing-review.json", {"listing_conflicts": [OTHER]})
    atomic(store.state("rt_min_daily", DAY) / "gaps.json", {slot: [] for slot in SLOTS})
    session = realtime.LiveSession(client, store, "a_stock", DAY)
    [summary] = await session.repair("rt", "1505", [CODE], datetime.now(SHANGHAI))
    assert summary["remaining"] == 0
    assert summary["status"] == "incomplete"
    assert summary["listing_conflicts"] == [OTHER]
    assert "unresolved" in summary["error"]


async def test_malformed_batch_does_not_discard_other_batches(client, monkeypatch):
    now = datetime(2024, 1, 3, 9, 30, 2, tzinfo=SHANGHAI)
    monkeypatch.setattr(realtime, "datetime", SimpleNamespace(now=lambda tz: now))
    codes = [f"{n:06d}.SZ" for n in range(1, 302)]

    async def quote(api, params, fields):
        if params["ts_code"] == codes[-1]:
            return pd.DataFrame([bar(codes[-1], 30)])
        return pd.DataFrame({"code": [codes[0]]})

    monkeypatch.setattr(client, "query", quote)
    session = realtime.LiveSession(client, client.store, "a_stock", DAY)
    info, error = await session.poll("rt_min", "0930", codes, now.replace(second=57))
    assert info["rows"] == 1
    assert "Malformed" in error["error"]
    assert info["missing"] == error["symbols"] == codes[:-1]


FUND = "158102.SZ"


def fund_pair():
    common = {"ts_code": FUND, "exchange": "SZ", "cname": "Example ETF", "mgr_name": "Manager"}
    return [
        dict(common, list_status="P", list_date=None, setup_date=None),
        dict(common, list_status="L", list_date=DAY, setup_date="20231220"),
    ]


@pytest.mark.parametrize("date", [DAY, None, ""])
def test_etf_pending_page_can_lack_dates(date):
    pending, listed = fund_pair()
    pending["list_date"] = date
    for rows in ([pending, listed], [listed, pending]):
        assert resolve_listings(rows, "20240102", etf=True)[0] == []
        selected, review = resolve_listings(rows, DAY, etf=True)
        assert selected == [listed]
        assert review == {"listed_over_unlisted": [FUND], "listing_conflicts": []}
        assert resolve_listings(rows, DAY)[0] == []


@pytest.mark.parametrize(
    "change",
    [
        {"list_status": "D"},
        {"list_status": "UN"},
        {"list_status": "L"},
        {"cname": "Another fund"},
        {"exchange": "SH"},
        {"mgr_name": "Other"},
        {"index_code": "123456"},
        {"setup_date": "20230101"},
        {"list_date": "20240101"},
    ],
)
def test_etf_status_or_identity_disagreement_cannot_be_inferred(change):
    pending, listed = fund_pair()
    rows, review = resolve_listings([pending | change, listed], DAY, etf=True)
    assert not rows
    assert review["listing_conflicts"] == [FUND]


@pytest.mark.parametrize("value", [None, "", "20241301", "20240104"])
def test_etf_status_alone_cannot_activate_a_listing(tmp_path, value):
    from finance_mcp import Market

    pending, listed = fund_pair()
    active = dict(listed, ts_code="158092.SZ")
    store = Market(tmp_path)
    for others in ([pending], [dict(listed, list_date=value)], [pending, dict(listed, list_date=value)]):
        store.publish("etf_basic", "static", pd.DataFrame([active, *others]))
        assert realtime.universe(store, DAY, True)[0] == [active["ts_code"]]


async def test_etf_overlap_keeps_live_and_auction_available(app, client, monkeypatch):
    store = client.store
    store.publish("trade_cal", "static", pd.DataFrame({"cal_date": [DAY], "is_open": [1]}))
    store.publish("stock_basic", "static", pd.DataFrame([pair(CODE)[1]]))
    bad = "158093.SZ"
    rows = [*fund_pair(), *[dict(r, ts_code=bad) for r in fund_pair()]]
    rows[-1]["cname"] = "Different fund"
    revision = store.publish("etf_basic", "static", pd.DataFrame(rows), status="conflicted")
    store.publish("stk_auction", DAY, pd.DataFrame({"ts_code": [CODE], "price": [9]}))
    store.publish("etf_auction", DAY, pd.DataFrame({"ts_code": [FUND, bad], "price": [2, 3]}))
    stock, _ = classified(store, "stk_auction", DAY)
    assert stock is not None
    assert stock["missing"] == []
    assert stock["listing_conflicts"] == []
    meta, quotes = classified(store, "etf_auction", DAY)
    assert meta is not None
    assert quotes is not None
    assert quotes["ts_code"].to_list() == [FUND]
    assert meta["listing_conflicts"] == [bad]
    assert meta["unclassified"] == [bad]
    assert meta["sources"]["etf_basic"]["static"] == revision["revision"]
    now = datetime(2024, 1, 3, 9, 31, 3, tzinfo=SHANGHAI)
    monkeypatch.setattr(realtime, "datetime", SimpleNamespace(now=lambda tz: now))

    async def quote(api, params, fields):
        assert params["ts_code"] == FUND
        assert api in {"rt_etf_min", "rt_etf_min_daily"}
        return pd.DataFrame([bar(FUND, 31 if api == "rt_etf_min" else 30)])

    monkeypatch.setattr(client, "query", quote)
    results = await realtime.LiveSession(client, store, "a_etf", DAY).collect(now)
    assert [item["rows"] for item in results] == [1, 1]
    assert read(store.state("rt_etf_min", DAY) / "universe.json") == [FUND]
    result = await app.call("tushare_coverage", dataset="rt_etf_min_0930", partition=DAY, view="combined")
    assert result.answer["complete"] is False
    assert result.answer["partition"]["received"] == 1
    assert result.answer["partition"]["listed_over_unlisted"] == [FUND]
    assert result.answer["partition"]["listing_conflicts"] == [bad]
    with pytest.raises(ValueError, match="Conflicting records"):
        store.snapshot(["etf_basic"])
