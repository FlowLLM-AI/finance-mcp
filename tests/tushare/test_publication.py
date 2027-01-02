"""Publish complete market partitions and retain the last verified revision."""

from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import Market
from finance_mcp.plugins.finance.components.tushare import pro as tushare
from finance_mcp.plugins.finance.data.tushare.collection.publication import validate
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY
from finance_mcp.plugins.finance.resources.tushare.fields import DAILY_FIELDS

from .samples import CODE, DAY, page


async def test_download_and_pin(app, monkeypatch, tmp_path):
    row = [CODE, DAY, *range(len(DAILY_FIELDS) - 2)]
    provider = AsyncMock(return_value=page(DAILY_FIELDS, row))
    monkeypatch.setattr(tushare, "request", provider)

    async def collect():
        response = await app.call("tushare_download", datasets=["daily"], day=DAY)
        assert response.success, response
        return response.answer[0]

    assert (await collect())["changed"]
    assert not (await collect())["changed"]
    pinned = Market(tmp_path / "resource/tushare").snapshot(["daily"])
    provider.return_value = page(DAILY_FIELDS, [*row[:2], 999, *row[3:]])
    assert (await collect())["changed"]
    assert pinned.table("daily", DAY)["open"][0] == 0
    args = {"dataset": "daily", "partition": DAY}
    assert (await app.call("tushare_read", **args, columns=["open"])).answer["rows"] == [{"open": 999}]
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    pinned.path("daily", DAY).write_bytes(b"broken")
    with pytest.raises(ValueError, match="Corrupt"):
        pinned.path("daily", DAY)


async def test_identical_us_listings_and_conflicting_quotes(app, client, monkeypatch):
    row = ["ABC", "Company", None, None]
    listings = {
        "fields": ["ts_code", "name", "list_date", "delist_date"],
        "items": [row, row, ["ABC", "Other", DAY, None]],
    }
    quotes = {
        "fields": ["ts_code", "trade_date", "exchange", "cum_adjfactor"],
        "items": [["ABC", DAY, "NYS", value] for value in (1, 0.95)],
    }
    provider = AsyncMock(side_effect=[{"code": 0, "data": data} for data in (listings, quotes)])
    monkeypatch.setattr(tushare, "request", provider)
    assert (await app.call("tushare_download", datasets=["us_basic"])).success
    assert len(pd.read_parquet(client.store.file("us_basic"))) == 2
    result = await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)
    assert result.success
    info = result.answer[0]
    assert info["status"] == "conflicted"
    assert (info["rows"], info["duplicates_removed"], info["conflict_keys"]) == (2, 0, 1)
    assert info["conflict_codes"] == ["ABC"]
    args = {"dataset": "us_adjfactor", "partition": DAY}
    coverage = (await app.call("tushare_coverage", **args)).answer
    assert not coverage["complete"]
    assert coverage["partition"]["status"] == "conflicted"
    assert not (await app.call("tushare_read", **args)).success
    raw = await app.call("tushare_read", **args, allow_conflicts=True)
    assert [r["cum_adjfactor"] for r in raw.answer["rows"]] == [0.95, 1]
    with pytest.raises(ValueError, match="Conflicting records"):
        client.store.snapshot(["us_adjfactor"])
    pinned = client.store.snapshot(["us_adjfactor"], allow_conflicts=True)
    assert pinned.table("us_adjfactor", DAY).height == 2

    # Different upstream order alone must never create a backup.
    reversed_quotes = dict(quotes, items=list(reversed(quotes["items"])))
    corrected = dict(quotes, items=quotes["items"][:1])
    provider.side_effect = [{"code": 0, "data": data} for data in (reversed_quotes, corrected)]
    again = await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)
    assert not again.answer[0]["changed"]
    assert len(list(client.store.file("us_adjfactor", DAY).parent.glob("us_adjfactor.*.parquet"))) == 1
    assert (await app.call("tushare_download", datasets=["us_adjfactor"], day=DAY)).success
    assert (await app.call("tushare_coverage", **args)).answer["complete"]
    assert (await app.call("tushare_read", **args)).success
    assert pinned.table("us_adjfactor", DAY).height == 2


def test_offline_duplicates_keep_only_original_maximal_rows():
    data = pd.DataFrame(
        [
            ["A", DAY, 7, None],
            ["A", DAY, 7, 2],
            ["A", DAY, 7, 2],
            ["B", DAY, None, 3],
            ["B", DAY, 5, None],
            ["C", DAY, 5, 2],
            ["C", DAY, 6, 2],
        ],
        columns=["ts_code", "trade_date", "open", "close"],
    )
    details = {}
    frame = validate(data, API_REGISTRY["daily"], details=details)
    assert details == {
        "status": "conflicted",
        "duplicates_removed": 2,
        "conflict_keys": 2,
        "conflict_codes": ["B", "C"],
    }
    assert frame.ts_code.tolist() == ["A", "B", "B", "C", "C"]
    assert frame.iloc[0].close == 2
    assert frame[frame.ts_code == "B"].isna().sum().sum() == 2
    assert len(validate(data, None)) == 6


def test_duplicate_minutes_stay_strict():
    frame = pd.DataFrame({"ts_code": [CODE] * 2, "trade_time": [DAY] * 2, "freq": ["1min"] * 2})
    with pytest.raises(ValueError, match="Duplicate records"):
        validate(frame, API_REGISTRY["stk_mins"], details={})


async def test_suspension_events_preserve_distinct_records_and_last_good_version(app, client, monkeypatch):
    name = "suspend_d"
    spec = API_REGISTRY[name]
    assert spec.market == "a_stock"
    assert spec.paginated
    assert len(API_REGISTRY) == 55
    timing = "10:40-10:50,11:28-13:08"
    first = page(spec.request_fields, [CODE, DAY, "S", timing], more=True)
    second = page(spec.request_fields, [CODE, DAY, "R", None])
    empty = {"code": 0, "data": {"fields": list(spec.request_fields), "items": []}}
    provider = AsyncMock(side_effect=[first, second, empty])
    monkeypatch.setattr(tushare, "request", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success, result
    assert [c.kwargs["json"]["params"] for c in provider.await_args_list] == [
        {"trade_date": DAY, "offset": 0, "limit": 1000},
        {"trade_date": DAY, "offset": 1, "limit": 1000},
    ]
    saved = client.store.info(name, DAY)
    table = client.store.snapshot([name], DAY, DAY).table(name, DAY)
    assert set(table.rows()) == {(CODE, DAY, "S", timing), (CODE, DAY, "R", None)}
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.answer[0]["status"] == "empty"
    assert client.store.info(name, DAY) == saved


def test_market_retention_and_claim(tmp_path):
    store = Market(tmp_path)
    day = "20241108"
    for i in range(9):
        frame = pd.DataFrame({"ts_code": [CODE], "close": [i]})
        store.publish("daily", day, frame)
        store.publish("hk_fina_indicator", "00700.HK", frame)
    folder = tmp_path / "a_stock" / "2024" / day
    assert (folder / "daily.json").is_file()
    assert len(list(folder.glob("daily.*.parquet"))) == 9
    assert len(list((tmp_path / "hk" / "hk_fina_indicator").glob("*.parquet"))) == 9
    with store.claim("daily", day), pytest.raises(ValueError, match="already"), store.claim("daily", day):
        pass
    with pytest.raises(ValueError, match=r"Unsafe|Invalid"):
        store.file("daily", "../home")
    with pytest.raises(ValueError, match="Superseded"):
        store.publish("daily", day, pd.DataFrame({"ts_code": [CODE]}), started="2000-01-01T00:00:00+08:00")


def test_publication_rolls_back_metadata_failure(tmp_path, monkeypatch):
    from finance_mcp.plugins.finance.data.tushare import store

    original = store.atomic
    market = Market(tmp_path)
    name = "us_fina_indicator"
    market.publish(name, "AAPL", pd.DataFrame({"close": [1]}))
    previous = market.info(name, "AAPL")

    def fail(path, data):
        if path == market.metadata(name, "AAPL"):
            raise OSError("full")
        original(path, data)

    monkeypatch.setattr(store, "atomic", fail)
    with pytest.raises(OSError, match="full"):
        market.publish(name, "AAPL", pd.DataFrame({"close": [2]}))
    assert market.info(name, "AAPL") == previous
    assert pd.read_parquet(market.file(name, "AAPL")).to_dict("records") == [{"close": 1}]


async def test_quote_refresh_tracks_new_resolved_and_revised_keys(app, client, monkeypatch):
    store = client.store
    name = "us_daily"
    old = pd.DataFrame(
        [
            {"ts_code": "CRIS", "trade_date": DAY, "adj_factor": 0.0, "pb": None, "vol": 100, "amount": 90},
            {
                "ts_code": "NXGLW",
                "trade_date": DAY,
                "adj_factor": 1.0,
                "pb": None,
                "vol": 37353,
                "amount": 99.6,
            },
            {"ts_code": "OLD", "trade_date": DAY, "adj_factor": 1.0, "pb": None, "vol": 1, "amount": 2},
        ]
    )
    initial = store.publish(name, DAY, old)
    snapshot = store.snapshot([name])
    new = pd.concat(
        [
            old.iloc[:1],
            old.iloc[:1].assign(adj_factor=None, pb=0.11),
            old.iloc[1:2].assign(vol=32350, amount=88.3),
            old.iloc[2:].assign(ts_code="NEW"),
        ],
        ignore_index=True,
    )
    req = {"datasets": [name], "day": DAY}

    async def collect(df):
        monkeypatch.setattr(client, "fetch", AsyncMock(return_value=df))
        result = await app.call("tushare_download", **req)
        assert result.success, result
        return result.answer[0]

    updated = await collect(new)
    assert updated["status"] == "conflicted"
    stats = updated["refresh"]
    assert stats["previous_revision"] == initial["revision"]
    assert stats["new_conflicts"] == 1
    assert stats["new_conflicts_sample"] == [{"ts_code": "CRIS", "trade_date": DAY}]
    assert stats["changed_fields"] == {"vol": 1, "amount": 1}
    assert stats["revised_keys"] == 1
    assert stats["added_keys"] == stats["removed_keys"] == 1
    assert stats["removed_keys_sample"][0]["ts_code"] == "OLD"
    assert snapshot.table(name, DAY).height == 3
    repeat = await collect(new.iloc[::-1])
    assert not repeat["changed"]
    assert repeat["refresh"] == stats
    current = await collect(new.drop(index=1))
    assert current["refresh"]["resolved_conflicts"] == 1
    assert not current["refresh"]["new_conflicts"]
    assert "status" not in current
    assert len(list(store.file(name, DAY).parent.glob(f"{name}.*.parquet"))) == 3


def test_refresh_ignores_row_order_and_distinguishes_deleted_conflict(tmp_path):
    store = Market(tmp_path)
    table = pd.DataFrame(
        {
            "ts_code": ["X", "X", "Y", "Z"],
            "trade_date": DAY,
            "vol": [1, 2, 3, 4],
            "amount": [None, None, None, 0],
        }
    )
    store.publish("us_daily", DAY, table, status="conflicted")
    stats = store.publish("us_daily", DAY, table.iloc[::-1], status="conflicted")["refresh"]
    assert stats["revised_keys"] == stats["new_conflicts"] == stats["resolved_conflicts"] == 0
    stats = store.publish("us_daily", DAY, table.tail(2).assign(amount=[0, None]))["refresh"]
    assert stats["removed_keys"] == 1
    assert not stats["resolved_conflicts"]
    assert stats["revised_keys"] == 2
    assert stats["changed_fields"] == {"amount": 2}
    path = store.file("us_daily", DAY)
    path.write_bytes(b"bad")
    with pytest.raises(ValueError, match="corrupt"):
        store.publish("us_daily", DAY, table)
    assert path.read_bytes() == b"bad"
