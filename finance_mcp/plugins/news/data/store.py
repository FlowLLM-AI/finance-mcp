"""One immutable row for each observed version, in local receipt order."""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, checked, lock_directory, read


def fingerprint(row):
    data = {k: v for k, v in row.items() if k not in ("first_seen_at", "received_at")}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


class Archive:
    def __init__(self, root, source):
        self.root, self.source = root, source
        self.folder = checked(root, source)
        self.state = checked(root, ".state", source)
        self.progress = checked(self.state, "fetch.json")
        self.cursors = checked(self.state, "cursors.json")

    def files(self):
        return [
            checked(self.folder, p.relative_to(self.folder))
            for p in sorted(self.folder.glob("????/????????.jsonl"))
        ]

    def status(self):
        state = read(self.progress, {})
        return {k: state.get(k) for k in ("last_success", "latest", "possible_gap")}

    def recent(self):
        return read(self.progress, {}).get("recent", {})

    def last_poll(self):
        return read(self.progress, {}).get("last_poll")

    @staticmethod
    def index_row(db, row, day, offset, size):
        """Keep only version boundaries and JSONL locations. The article lives in one file."""
        key = row["news_id"]
        received = row["received_at"]
        db.execute("UPDATE versions SET until=? WHERE id=? AND until IS NULL", (received, key))
        db.execute(
            "INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)",
            (
                key,
                fingerprint(row),
                row["first_seen_at"],
                row.get("modified_at"),
                received,
                row.get("published_at") or received,
                row.get("scheduled_at", "")[:10],
                day,
                offset,
                size,
            ),
        )

    @contextmanager
    def index(self, files, *, write=False):
        """Recover an interrupted append from the journal. A read never writes to disk."""
        path = checked(self.state, "index.sqlite3")
        location = str(path) if write else path.as_uri() + "?mode=ro" if path.exists() else ":memory:"
        with closing(sqlite3.connect(location, uri=True)) as db, db:
            if write or location == ":memory:":
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS versions (
                        id TEXT, digest TEXT, first_seen TEXT, modified TEXT, received TEXT,
                        stamp TEXT, scheduled TEXT, day TEXT, pos INTEGER, size INTEGER, until TEXT
                    );
                    CREATE UNIQUE INDEX IF NOT EXISTS current_id ON versions(id) WHERE until IS NULL;
                    CREATE INDEX IF NOT EXISTS publication ON versions(stamp,id);
                """)
            checkpoint = db.execute(
                "SELECT day,pos+size FROM versions ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            day, offset = checkpoint or ("", 0)
            if (
                not write
                and files
                and (day, offset) != (files[-1].stem, files[-1].stat().st_size)
                and location != ":memory:"
            ):
                # The data file was replaced just before the process stopped. Rebuild in memory.
                with closing(sqlite3.connect(":memory:")) as snapshot:
                    db.backup(snapshot)
                    self.replay(snapshot, files, day, offset)
                    yield snapshot
                return
            if write or location == ":memory:":
                self.replay(db, files, day, offset)
            yield db

    def replay(self, db, files, day, offset):
        for path in files:
            if path.stem < day:
                continue
            with path.open("rb") as stream:
                stream.seek(offset if path.stem == day else 0)
                for line in stream:
                    self.index_row(db, json.loads(line), path.stem, stream.tell() - len(line), len(line))

    def save(self, batch, *, manual_range=False):
        with lock_directory(self.folder), self.index(self.files(), write=True) as db:
            now = datetime.now(SHANGHAI)
            receipt = now.isoformat(timespec="microseconds")
            path = checked(self.folder, now.strftime("%Y/%Y%m%d.jsonl"))
            state = read(self.progress, {})
            previous = set(state.get("ids", []))
            ids = [row["news_id"] for row in batch]
            gap = state.get("possible_gap")
            if not manual_range and previous and ids and previous.isdisjoint(ids):
                gap = {"since": state.get("last_poll", state["last_success"]), "until": receipt}
            counts = {"inserted": 0, "updated": 0, "unchanged": 0}
            additions = bytearray()
            offset = path.stat().st_size if path.exists() else 0
            recent = state.get("recent", {})
            latest = state.get("latest")
            for item in batch:
                key = item["news_id"]
                row = {"source": self.source, "kind": "news", "time_precision": "second", **item}
                prior = db.execute(
                    "SELECT digest,first_seen,modified FROM versions WHERE id=? AND until IS NULL", (key,)
                ).fetchone()
                modified = item.get("modified_at")
                stamp = item.get("published_at")
                if stamp:
                    latest = max(latest or "", stamp)
                    if self.source == "cls" and not manual_range:
                        recent[key] = stamp
                digest = fingerprint(row)
                if prior and (prior[0] == digest or (modified and prior[2] and modified < prior[2])):
                    counts["unchanged"] += 1
                    continue
                counts["updated" if prior else "inserted"] += 1
                first = prior[1] if prior else receipt
                row.update(first_seen_at=first, received_at=receipt)
                line = (json.dumps(row, ensure_ascii=False) + "\n").encode()
                self.index_row(db, row, path.stem, offset + len(additions), len(line))
                additions.extend(line)
            if additions:
                data = path.read_bytes() if path.exists() else b""
                atomic(path, data + additions)
            db.commit()
            if not manual_range:
                state["ids"] = ids
                state["last_poll"] = receipt
            anchors = sorted(recent.items(), key=lambda pair: pair[1], reverse=True)[:10]
            state.update(last_success=receipt, latest=latest, recent=dict(anchors), possible_gap=gap)
            atomic(self.progress, state)
            return {**counts, "latest": latest, "possible_gap": gap}

    def changes(self, *, limit, cursor=None, consumer=None):
        """Return versions in receipt order and advance only a named reader."""
        if not self.folder.exists():
            return {"items": [], "next_cursor": cursor}
        with lock_directory(self.folder):
            cursors = read(self.cursors, {}) if consumer else {}
            position = cursors.get(consumer) if consumer else cursor
            day, offset = position.split(":") if position else ("", 0)
            items = []
            for path in self.files():
                if path.stem < day:
                    continue
                skip = int(offset) if path.stem == day else 0
                for line, row in enumerate(rows(path), 1):
                    if line <= skip:
                        continue
                    items.append(row)
                    position = f"{path.stem}:{line}"
                    if len(items) >= limit:
                        break
                if len(items) >= limit:
                    break
            if items and consumer:
                cursors[consumer] = position
                atomic(self.cursors, cursors)
            return {"items": items, "next_cursor": position}

    def query(self, req):
        """Read the latest visible version of each story without updating reader state."""
        if not self.folder.exists():
            if req.as_of:
                return {"items": [], "status": "insufficient_history"}
            return {"items": []}
        with lock_directory(self.folder), self.index(self.files()) as db:
            return self.select(db, req)

    def select(self, db, req):
        cutoff = req.as_of.astimezone(SHANGHAI).isoformat(timespec="microseconds") if req.as_of else None
        start = req.start
        end = req.end
        if req.days:
            today = (req.as_of or datetime.now(SHANGHAI)).astimezone(SHANGHAI).date()
            start = today - timedelta(days=req.days - 1)
            end = today + timedelta(days=1)
        conditions = ["until IS NULL"]
        values = []
        if cutoff:
            first = db.execute("SELECT received FROM versions ORDER BY rowid LIMIT 1").fetchone()
            if not first or first[0] > cutoff:
                return {"items": [], "status": "insufficient_history"}
            conditions = ["received<=?", "(until IS NULL OR until>?)"]
            values.extend([cutoff, cutoff])
        for clause, day in (("stamp>=?", start), ("stamp<?", end), ("scheduled=?", req.scheduled_day)):
            if day:
                conditions.append(clause)
                values.append(day.isoformat())
        sql = (
            "SELECT day,pos,size FROM versions WHERE "
            + " AND ".join(conditions)
            + " ORDER BY stamp DESC,id DESC LIMIT ?"
        )
        items = []
        for day, offset, size in db.execute(sql, (*values, req.limit)):
            path = checked(self.folder, day[:4], day + ".jsonl")
            with path.open("rb") as stream:
                stream.seek(offset)
                items.append(json.loads(stream.read(size)))
        return {"items": items}
