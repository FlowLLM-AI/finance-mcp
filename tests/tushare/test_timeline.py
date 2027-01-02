"""Synthetic, timezone-aware publication history and standalone migration."""

import hashlib
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from runpy import run_path

import pandas as pd
import pytest

from finance_mcp import Market

MIGRATION = run_path(str(Path(__file__).parents[2] / "scripts/migrate_tushare.py"))

DAY = "20261231"


def test_snapshot_replays_returns_and_unchanged_downloads(tmp_path):
    store = Market(tmp_path)
    frame = pd.DataFrame({"close": [1]})
    first = store.publish("daily", DAY, frame)
    pin = store.snapshot(["daily"])
    same = store.publish("daily", DAY, frame)
    middle = store.publish("daily", DAY, frame.assign(close=2))
    last = store.publish("daily", DAY, frame)
    assert not same["changed"]
    assert [first["published_at"], middle["published_at"], last["published_at"]] == [
        h["published_at"] for h in json.loads(store.metadata("daily", DAY).read_bytes())["history"]
    ]
    assert first["revision"] == last["revision"] != middle["revision"]
    assert pin.table("daily", DAY).item() == 1
    assert pin.version == store.snapshot(["daily"]).version
    utc = datetime.fromisoformat(middle["published_at"]).astimezone(UTC)
    at = store.snapshot(["daily"], DAY, DAY, as_of=utc.isoformat())
    assert at.table("daily", DAY).item() == 2
    before = datetime.fromisoformat(first["published_at"]) - timedelta(microseconds=1)
    with pytest.raises(FileNotFoundError):
        store.snapshot(["daily"], as_of=before)
    with pytest.raises(ValueError, match="time zone"):
        store.snapshot(["daily"], as_of="2026-12-31 15:00:00")
    with pytest.raises(ValueError, match="Reserved"):
        store.publish("daily", DAY, frame, published_at="2026-12-31T12:00:00+08:00")


def test_batch_times_are_checked_before_first_publication(tmp_path):
    store = Market(tmp_path)
    frame = pd.DataFrame({"n": [1]})
    with pytest.raises(ValueError, match="time zone"):
        store.publish("daily", DAY, frame, started="2026-12-31T08:00:00")
    assert not store.has_files("daily", DAY)
    store.publish("daily", DAY, frame, started="2026-12-31T08:00:00+08:00")
    newer = store.publish("daily", DAY, frame, started="2026-12-31T01:00:00Z")
    assert newer["started"] == "2026-12-31T09:00:00+08:00"
    with pytest.raises(ValueError, match="Superseded"):
        store.publish("daily", DAY, frame, started="2026-12-31T08:30:00+08:00")


def test_conflicts_and_future_dates_are_selected_at_cutoff(tmp_path):
    store = Market(tmp_path)
    frame = pd.DataFrame({"n": [1]})
    store.publish("stock_basic", "static", frame)
    bad = store.publish("daily", DAY, frame, status="conflicted")
    clean = store.publish("daily", DAY, frame)
    store.publish("daily", "20270104", frame)
    with pytest.raises(ValueError, match="Conflicting"):
        store.snapshot(["daily"], as_of=bad["published_at"])
    good = store.snapshot(["stock_basic", "daily"], as_of=clean["published_at"])
    assert list(good.partitions["daily"]) == [DAY]
    assert good.table("stock_basic").item() == 1


def test_uncommitted_and_unindexed_files_are_invisible(tmp_path):
    store = Market(tmp_path)
    data = pd.DataFrame({"close": [1]}).to_parquet(index=False)
    revision = hashlib.sha256(data).hexdigest()
    path = store.version_path("daily", DAY, revision)
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    path.with_name("daily.parquet").write_bytes(data)
    assert not store.days("daily")
    assert store.has_files("daily", DAY)
    with pytest.raises(ValueError, match="unavailable"):
        store.resolve("daily", DAY, revision)
    with pytest.raises(FileNotFoundError):
        store.file("daily", DAY)


def test_standalone_migration_keeps_evidence_and_fails_closed(tmp_path, monkeypatch):
    root = tmp_path / "input"
    new = tmp_path / "output"
    state = root / ".state" / "daily" / DAY
    data = root / "a_stock" / "2026" / DAY
    for folder in [data, state, root / ".observations"]:
        folder.mkdir(parents=True)
    new_file = data / "daily.parquet"
    previous = state / "retained.parquet"

    def table(path, value):
        pd.DataFrame({"n": [value]}).to_parquet(path, index=False)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    a = table(previous, 1)
    b = table(new_file, 2)
    unknown = table(data / "tmp", 3)
    (data / "tmp").rename(data / f"daily.before-20270101-{unknown[:8]}.parquet")
    events = []
    for i, rev in enumerate([a, "c" * 64, b]):
        stamp = f"2027-01-02T0{i}:00:00+08:00"
        events.append(
            {
                "dataset": "daily",
                "day": DAY,
                "rows": 1,
                "revision": rev,
                "started": stamp,
                "observed_at": stamp,
            }
        )
    (state / "info.json").write_text(json.dumps(events[-1]))
    (state / "universe.json").write_text("[]")
    log = root / ".observations" / "2027-01-02.jsonl"
    log.write_text("".join(json.dumps(dict(e, finished=e["observed_at"])) + "\n" for e in events))

    backup = tmp_path / "backup" / "daily" / DAY
    backup.mkdir(parents=True)
    earlier = table(backup / "original.parquet", 0)
    stamp = "2027-01-01T23:00:00+08:00"
    (backup / "info.json").write_text(
        json.dumps(dict(events[0], revision=earlier, observed_at=stamp, started=stamp))
    )

    def run(action):
        args = ["migrate", action, str(root), str(new), str(tmp_path / "proof.jsonl")]
        args.extend(["--backup", str(tmp_path / "backup")])
        monkeypatch.setattr(sys, "argv", args)
        MIGRATION["main"]()

    run("copy")
    # A scheduled refresh between the copy and freeze can evict a pre-copied version.
    (data / f"daily.before-20270101-{unknown[:8]}.parquet").unlink()
    for action in ["index", "index", "verify"]:
        run(action)
    store = Market(new)
    assert store.snapshot(["daily"]).table("daily", DAY).item() == 2
    assert store.snapshot(["daily"], as_of=events[0]["observed_at"]).table("daily", DAY).item() == 1
    assert store.resolve("daily", DAY, unknown).is_file()
    assert store.snapshot(["daily"], as_of=stamp).table("daily", DAY).item() == 0
    assert not list(new.rglob("original.parquet"))
    monkeypatch.setattr(
        sys,
        "argv",
        ["migrate", "copy", str(root), str(tmp_path / "other"), str(tmp_path / "proof.jsonl")],
    )
    with pytest.raises(SystemExit):
        MIGRATION["main"]()
    with pytest.raises(FileNotFoundError, match="Unavailable"):
        store.snapshot(["daily"], as_of=events[1]["observed_at"])
    with pytest.raises(FileNotFoundError):
        store.snapshot(["daily"], as_of="2026-12-31T23:59:59+08:00")
    assert not list(new.rglob("info.json"))
    assert (new / state.relative_to(root) / "universe.json").read_text() == "[]"
    assert new_file.is_file()
    assert previous.is_file()
    stale = new / ".pending" / DAY / "extra"
    stale.parent.mkdir(parents=True)
    stale.touch()
    with pytest.raises(ValueError, match="Unaccounted"):
        run("verify")
    stale.unlink()
    path = store.file("daily", DAY)
    before = path.stat()
    with path.open("r+b") as stream:
        stream.write(b"bad")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    with pytest.raises(RuntimeError, match="Incomplete"):
        run("verify")
    assert hashlib.sha256(new_file.read_bytes()).hexdigest() == b


@pytest.mark.parametrize(
    ("path", "identity"),
    [
        ("us/us_fina_indicator/PVILF!AA.parquet", ("us_fina_indicator", "PVILF!AA")),
        ("hk/hk_fina_indicator/00013!.HK.parquet", ("hk_fina_indicator", "00013!.HK")),
        ("a_stock/realtime/20261231/rt_min/0930.parquet", ("rt_min_0930", DAY)),
        ("queries/rt_k/20261231-abcdef.parquet", ("rt_k", "20261231-abcdef")),
        ("a_stock/stock_basic.parquet", ("stock_basic", "static")),
    ],
)
def test_migration_partition_layout(path, identity):
    assert MIGRATION["partition"](Path(path)) == identity
