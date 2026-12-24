"""Exercise full refreshes and revision retention without provider requests."""

import json
import os
import stat
from datetime import datetime
from unittest.mock import AsyncMock

import pandas as pd
import pytest

from finance_mcp import FinanceMcpApp, Market
from finance_mcp.components.tushare.api import API_REGISTRY
from finance_mcp.components.tushare.collection.history import History
from finance_mcp.components.tushare.quality.minutes import grid
from finance_mcp.components.tushare.store import digest
from finance_mcp.utils.dates import SHANGHAI

DAY = "20240103"
CODES = ["600000.SH", "000001.SZ"]


@pytest.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)
    async with FinanceMcpApp(workspace={"root": str(tmp_path)}) as service:
        yield service


@pytest.mark.parametrize(
    "name", ["daily", "fund_daily", "etf_basic", "stock_basic", "hk_basic", "us_basic", "us_etf_basic"]
)
async def test_one_new_ticker_cannot_mask_missing_old_ticker(app, monkeypatch, name):
    client = await app.graph.get("tushare", "default")
    store = client.store
    part = "static" if name.endswith("_basic") else DAY
    original = pd.DataFrame({"ts_code": CODES, "trade_date": DAY, "close": 2.0})
    if name in {"daily", "fund_daily"}:
        original = original.assign(open=1.0, high=3.0, low=1.0)
    if name == "us_basic":
        original = original.assign(list_date="20110101", delist_date=None, name=CODES)
    before = store.publish(name, part, original)
    provider = AsyncMock()
    monkeypatch.setattr(client, "fetch", provider)
    for bad in (
        original.head(1),
        original.assign(ts_code=[CODES[0], "000002.SZ"]),
        original.drop(columns="close"),
    ):
        provider.return_value = bad
        result = await app.call("tushare_download", datasets=[name], day=DAY)
        assert not result.success
        assert "previously published" in result.metadata["failures"][0]["error"]
        assert digest(store.file(name, part)) == before["revision"]
        assert store.info(name, part)["revision"] == before["revision"]
    provider.return_value = original.assign(close=3.0)
    assert (await app.call("tushare_download", datasets=[name], day=DAY)).success


@pytest.mark.parametrize(
    ("name", "code"), [("hk_fina_indicator", "00013!.HK"), ("us_fina_indicator", "AAPL")]
)
async def test_financial_key_loss_keeps_prior_history_and_cutoff(app, monkeypatch, name, code):
    client = await app.graph.get("tushare", "default")
    store = client.store
    row = dict.fromkeys(API_REGISTRY[name].sort_fields, DAY)
    row["ts_code"] = code
    frame = pd.DataFrame([dict(row, end_date=end) for end in ("20230331", "20230630")])
    before = store.publish(name, code, frame, cutoff="20240102")
    params = {"ts_code": code}
    provider = AsyncMock(return_value=frame.assign(end_date=["20230630", "20230930"]))
    monkeypatch.setattr(client, "fetch", provider)
    history = History(
        client, datetime.now(SHANGHAI), "us_financial" if code == "AAPL" else "hk_financial", True
    )
    (failed,) = await history.collect_day(name, DAY, params)
    assert "financial keys" in failed["error"]
    assert store.info(name, code)["cutoff"] == "20240102"
    assert digest(store.file(name, code)) == before["revision"]
    provider.return_value = pd.concat([frame, frame.head(1).assign(end_date="20230930")])
    updated = await app.call("tushare_download", datasets=[name], day=DAY, params=params)
    assert updated.success
    assert updated.answer[0]["rows"] == 3
    assert store.resolve(name, code, before["revision"]).name == "retained.parquet"
    assert list(store.file(name, code).parent.glob("*.parquet")) == [store.file(name, code)]


async def test_quotes_reject_net_key_loss_but_allow_conflict_resolution(app, monkeypatch):
    client = await app.graph.get("tushare", "default")
    name = "us_daily"
    quotes = pd.DataFrame({"ts_code": ["ABC", "DEF"], "trade_date": DAY, "close": [10.0, 20.0]})
    conflicting = pd.concat([quotes, quotes.head(1).assign(close=11.0)], ignore_index=True)
    pin = client.store.publish(name, DAY, conflicting, status="conflicted")
    provider = AsyncMock(return_value=quotes.head(1))
    monkeypatch.setattr(client, "fetch", provider)
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert not result.success
    assert digest(client.store.file(name, DAY)) == pin["revision"]
    provider.return_value = quotes
    result = await app.call("tushare_download", datasets=[name], day=DAY)
    assert result.success
    assert result.answer[0]["refresh"]["resolved_conflicts"] == 1


def bars(freq, codes):
    times = sorted(grid(DAY, freq))
    return pd.concat(
        [
            pd.DataFrame(
                {
                    "ts_code": code,
                    "trade_time": times,
                    "freq": freq,
                    "open": 1,
                    "low": 1,
                    "high": 1,
                    "close": 1,
                    "vol": 1,
                    "amount": 1,
                }
            )
            for code in codes
        ],
        ignore_index=True,
    )


@pytest.mark.parametrize("prefix", ["stk", "etf"])
async def test_preexisting_short_daily_cannot_shrink_any_minute_frequency(app, monkeypatch, prefix):
    client = await app.graph.get("tushare", "default")
    store = client.store
    daily = "daily" if prefix == "stk" else "fund_daily"
    roster = pd.DataFrame({"ts_code": CODES})
    if prefix == "etf":
        store.publish("etf_basic", "static", roster)
    store.publish(daily, DAY, roster.head(1))
    before = {}
    for freq in ("1min", "5min", "15min"):
        dataset = f"{prefix}_mins_{freq}"
        before[dataset] = store.publish(dataset, DAY, bars(freq, CODES))["revision"]

    async def query(endpoint, params, *args, **kwargs):
        return bars(params["freq"], params["ts_code"].split(","))

    monkeypatch.setattr(client, "query", query)
    jobs = [prefix + "_mins_1min", prefix + "_mins"]
    failed = await app.call("tushare_download", datasets=jobs, day=DAY)
    assert not failed.success
    assert len(failed.metadata["failures"]) == 3
    for name, revision in before.items():
        assert digest(store.file(name, DAY)) == revision
        coverage = await app.call("tushare_coverage", dataset=name, partition=DAY)
        assert not coverage.answer["complete"]
    store.publish(daily, DAY, roster)
    assert (await app.call("tushare_download", datasets=jobs, day=DAY)).success


@pytest.mark.parametrize("origin", ["native", "validated_staging"])
def test_origin_alone_does_not_archive_a_repair(tmp_path, origin):
    store = Market(tmp_path)
    frame = pd.DataFrame({"ts_code": CODES})
    store.publish("stock_basic", "static", frame, origin=origin)
    same = store.publish("stock_basic", "static", frame)
    assert same["origin"] == origin
    changed = store.publish("stock_basic", "static", frame.assign(name=CODES), full_refresh=True)
    assert "origin" not in changed
    assert not (store.state("stock_basic", "static") / "repairs").exists()
    with pytest.raises(ValueError, match="repair record"):
        store.publish("stock_basic", "static", frame, repair={})


def test_repair_evidence_survives_reencoding_and_later_revisions(tmp_path):
    store = Market(tmp_path)
    name = "etf_mins_15min"
    frame = bars("15min", CODES).astype({"amount": "float64"})
    evidence: dict = {
        "origin": "native_review",
        "repair": {
            "intervals": {"rows": 1026},
            "reconciliation": {"matched": 2},
            "commit": "1234567",
            "codes": CODES,
            "previous_revision": "b" * 64,
        },
    }
    store.publish(name, DAY, frame, **evidence, missing=["stale"])
    path = store.file(name, DAY)
    state = store.state(name, DAY)
    # A change in compression alone must not change the pinned revision.
    frame.to_parquet(path, compression="snappy", index=False)
    previous = store.info(name, DAY)
    assert previous is not None
    previous["revision"] = digest(path)
    (state / "info.json").write_text(json.dumps(previous))
    for _ in range(2):
        result = store.publish(name, DAY, frame, full_refresh=True)
        assert not result["changed"]
        assert result["revision"] == previous["revision"]
        assert "missing" not in result
        for key, value in evidence.items():
            assert result[key] == value
    original = store.info(name, DAY)
    for price in (2, 3, 4):
        changed = store.publish(name, DAY, frame.assign(close=price, high=price), full_refresh=True)
        assert "repair" not in changed
    (saved,) = (state / "repairs" / previous["revision"]).glob("*.json")
    assert json.loads(saved.read_text()) == original
    assert digest(store.resolve(name, DAY, previous["revision"])) == previous["revision"]


@pytest.mark.parametrize(
    ("name", "field", "window"),
    [
        ("adj_factor", "adj_factor", None),
        ("adj_factor", "adj_factor", "close"),
        ("fund_adj", "adj_factor", "close"),
        ("hk_adjfactor", "cum_adjfactor", "hk_close"),
        ("us_adjfactor", "cum_adjfactor", "us_close"),
    ],
)
async def test_factor_refresh_protects_original_keys(app, monkeypatch, name, field, window):
    client = await app.graph.get("tushare", "default")
    store = client.store
    frame = pd.DataFrame({"ts_code": CODES, "trade_date": DAY, field: [1.0, 2.0]})
    if name == "us_adjfactor":
        frame = frame.assign(ts_code="ABC", exchange=["NAS", "NYS"])
    store.publish(name, DAY, frame)
    original = store.info(name, DAY)
    provider = AsyncMock()
    monkeypatch.setattr(client, "fetch", provider)
    history = History(client, datetime.now(SHANGHAI), window, window is not None)
    for bad in (
        frame.tail(1),
        frame.assign(ts_code=["NEW", frame.ts_code.iloc[1]]),
        frame.drop(columns=field),
        frame.assign(**{field: None}),
    ):
        provider.return_value = bad
        (result,) = await history.collect_day(name, DAY, {})
        assert "error" in result
        assert store.info(name, DAY) == original
        assert digest(store.file(name, DAY)) == original["revision"]
    provider.return_value = frame.assign(**{field: 3.0})
    (result,) = await history.collect_day(name, DAY, {})
    assert result["changed"]


async def test_listing_intervals_survive_reused_ticker(app, monkeypatch):
    client = await app.graph.get("tushare", "default")
    frame = pd.DataFrame(
        {
            "ts_code": "ABC",
            "list_date": ["20100101", "20210101"],
            "delist_date": ["20200101", None],
            "name": ["First", "Second"],
        }
    )
    before = client.store.publish("us_basic", "static", frame)
    provider = AsyncMock(return_value=frame.tail(1))
    monkeypatch.setattr(client, "fetch", provider)
    result = await app.call("tushare_download", datasets=["us_basic"])
    assert not result.success
    assert digest(client.store.file("us_basic")) == before["revision"]
    provider.return_value = frame.assign(delist_date=["20200101", DAY], name=["First", "Renamed"])
    assert (await app.call("tushare_download", datasets=["us_basic"])).success


@pytest.mark.parametrize("name", ["daily", "fund_daily"])
async def test_empty_price_columns_fail_publication_and_coverage(app, monkeypatch, name):
    client = await app.graph.get("tushare", "default")
    store = client.store
    frame = pd.DataFrame(
        {"ts_code": CODES, "trade_date": DAY, "open": 1.0, "high": 1.5, "low": 0.9, "close": [None, 1.0]}
    )
    provider = AsyncMock()
    monkeypatch.setattr(client, "fetch", provider)
    request = {"datasets": [name], "day": DAY}
    provider.return_value = frame.assign(close=None)
    assert not (await app.call("tushare_download", **request)).success
    assert store.info(name, DAY) is None
    store.publish(name, DAY, provider.return_value)
    coverage = await app.call("tushare_coverage", dataset=name, partition=DAY)
    assert not coverage.answer["complete"]
    provider.return_value = frame
    assert (await app.call("tushare_download", **request)).success
    valid = store.info(name, DAY)
    for bad in (frame.assign(close=None), frame.assign(open=float("inf")), frame.assign(close="--")):
        provider.return_value = bad
        assert not (await app.call("tushare_download", **request)).success
        assert store.info(name, DAY) == valid
    assert (await app.call("tushare_coverage", dataset=name, partition=DAY)).answer["complete"]


@pytest.mark.parametrize("existing", [True, False])
def test_sync_failure_after_metadata_rename_is_retryable(tmp_path, monkeypatch, existing):
    store = Market(tmp_path)
    frame = pd.DataFrame(
        {"ts_code": CODES, "trade_date": DAY, "open": 1.0, "low": 1.0, "high": 2.0, "close": 1.0}
    )
    if existing:
        store.publish("daily", DAY, frame)
    before = store.info("daily", DAY)
    sync = os.fsync

    def fail(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode) and store.info("daily", DAY) != before:
            raise OSError("metadata directory sync failed")
        sync(fd)

    with monkeypatch.context() as m:
        m.setattr(os, "fsync", fail)
        with pytest.raises(OSError, match="metadata directory sync failed"):
            store.publish("daily", DAY, frame.assign(close=2.0), full_refresh=True)
    assert store.info("daily", DAY) == before
    assert digest(store.file("daily", DAY)) == (before or {}).get("revision")
    assert store.publish("daily", DAY, frame.assign(close=2.0), full_refresh=True)["changed"]


def test_repeated_repairs_share_bytes_but_keep_both_events(tmp_path):
    store = Market(tmp_path)
    frame = pd.DataFrame(
        {"ts_code": CODES, "trade_date": DAY, "open": 1.0, "low": 1.0, "high": 2.0, "close": 1.0}
    )
    for commit in ("first", "second"):
        store.publish("daily", DAY, frame, repair={"commit": commit})
        store.publish("daily", DAY, frame.assign(close=2.0), full_refresh=True)
    folder = store.state("daily", DAY) / "repairs"
    assert len(list(folder.rglob("*.parquet"))) == 1
    commits = {json.loads(p.read_text())["repair"]["commit"] for p in folder.rglob("*.json")}
    assert commits == {"first", "second"}


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("stage", ["before_data", "after_data", "after_metadata"])
def test_interrupted_publication_recovers_on_retry(tmp_path, monkeypatch, existing, stage):
    from finance_mcp.components.tushare import store as storage

    store = Market(tmp_path)
    name = "stock_basic"
    original = pd.DataFrame({"ts_code": CODES, "name": ["First", "Second"]})
    updated = original.assign(name=["First", "Updated"])
    if existing:
        store.publish(name, "static", original)
    previous = store.info(name)
    write = storage.atomic

    def interrupt(path, data):
        if stage == "before_data" and path == store.file(name):
            raise SystemExit("process stopped")
        write(path, data)
        if (stage == "after_data" and path == store.file(name)) or (
            stage == "after_metadata" and path.name == "info.json"
        ):
            raise SystemExit("process stopped")

    with monkeypatch.context() as m:
        m.setattr(storage, "atomic", interrupt)
        with pytest.raises(SystemExit, match="process stopped"):
            store.publish(name, "static", updated, full_refresh=True)
    result = Market(tmp_path).publish(name, "static", updated, full_refresh=True)
    assert result["changed"] is (stage != "after_metadata")
    assert digest(store.file(name)) == result["revision"]
    if previous:
        assert digest(store.resolve(name, "static", previous["revision"])) == previous["revision"]
    assert not (store.state(name, "static") / "publishing.json").exists()


def test_repair_metadata_change_without_new_bytes(tmp_path):
    store = Market(tmp_path)
    frame = pd.DataFrame({"ts_code": CODES})
    repair = {"commit": "first", "codes": CODES}
    first = store.publish("stock_basic", "static", frame, repair=repair)
    second = store.publish("stock_basic", "static", frame, repair={"commit": "second"})
    assert second["revision"] == first["revision"]
    assert second["repair"] == {"commit": "second"}
    (record,) = (store.state("stock_basic", "static") / "repairs" / first["revision"]).glob("*.json")
    assert json.loads(record.read_text())["repair"]["commit"] == "first"


@pytest.mark.parametrize("existing", [False, True])
def test_interruption_mid_rollback_restores_metadata(tmp_path, existing):
    store = Market(tmp_path)
    name = "stock_basic"
    frame = pd.DataFrame({"ts_code": CODES})
    if existing:
        store.publish(name, "static", frame)
    old = store.info(name)
    newer = store.publish(name, "static", frame.assign(label="new"))
    # Reproduce a crash after restoring the old file but before restoring info.json.
    journal = store.state(name, "static") / "publishing.json"
    journal.write_text(json.dumps(old or {"creating": newer["revision"]}))
    if old:
        os.replace(store.resolve(name, "static", old["revision"]), store.file(name))
    else:
        store.file(name).unlink()
    result = store.publish(name, "static", frame, full_refresh=True)
    assert result["changed"] is not existing
    assert digest(store.file(name)) == result["revision"]
    assert (store.info(name) or {}).get("revision") == result["revision"]
    assert not journal.exists()
