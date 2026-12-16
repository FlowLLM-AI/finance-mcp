"""Atomic JSON page commits are authoritative. SQLite is a disposable lookup index."""

import asyncio
import fcntl
import sqlite3
import time
from contextlib import asynccontextmanager, closing, contextmanager
from datetime import UTC, datetime

from flowllm import register

from ...utils.files import atomic, read
from .base import Conflict
from .cleanup import dates, read_day, schedule
from .identity import content_revision
from .models import Checkpoint, PageCommit, SavedResource, utcnow
from .ports import DEFAULT_SCHEMA, RunStore
from .storage import child, exclusive


def dump(model):
    return model.model_dump(mode="json")


@register("journal")
class JournalRunStore(RunStore):
    def open(self, connector, scope, schema=DEFAULT_SCHEMA):
        workspace = self.app.paths.workspace if self.app else self.settings["workspace"]
        return LocalJournal(workspace, connector, schema)


class LocalJournal:
    def __init__(self, workspace, instance, schema=DEFAULT_SCHEMA):
        self.schema = schema
        self.instance = instance
        self.root = child(workspace, "state", instance)
        self.pages = child(self.root, "pages")
        self.runs = child(self.root, "runs")
        self.unresolved = child(self.root, "unresolved")
        self.outbox = child(self.root, "outbox")

    def marker(self, folder, run_id):
        return child(folder, run_id + ".json")

    def path(self, run_id, file):
        return child(self.runs, run_id, file + ".json")

    def reserved(self, run_id, subject, signature):
        old = read(self.path(run_id, "start"))
        if not old:
            return None
        if old["subject"] != subject or old["signature"] != signature:
            raise Conflict()
        return self.schema.request.model_validate(old["request"])

    def reserve(self, request, subject, signature):
        with exclusive(self.root):
            old = self.reserved(request.run_id, subject, signature)
            if old:
                return old
            path = self.path(request.run_id, "start")
            atomic(
                path,
                {
                    "request": dump(request),
                    "started_at": utcnow().isoformat(),
                    "requires_delivery": self.schema.requires_delivery,
                    "subject": subject,
                    "signature": signature,
                },
            )
        return request

    @contextmanager
    def claim(self, run_id):
        # Only the run is locked during network I/O. A process exit releases this lock.
        folder = child(self.runs, run_id)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with child(folder, "run.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
            else:
                yield True

    def _begin(self, request):
        run_id = request.run_id
        start = read(self.path(run_id, "start"))
        if start is None:
            self.reserve(request, "local", content_revision(request.model_dump_json()))
        elif self.schema.request.model_validate(start["request"]) != request:
            raise Conflict()
        marker = self.marker(self.unresolved, run_id)
        if marker.exists():
            self._recover(run_id)
        previous = self.result(run_id)
        if previous:
            return previous.metadata
        atomic(marker, {})
        return None

    @asynccontextmanager
    async def run(self, request):
        if self.instance != request.connector:
            raise ValueError("invalid connector")
        while True:
            with self.claim(request.run_id) as acquired:
                if acquired:
                    previous = await asyncio.to_thread(self._begin, request)
                    yield previous
                    return
            await asyncio.sleep(0.05)

    def recover(self):
        for marker in self.unresolved.glob("*.json"):
            with self.claim(marker.stem) as acquired:
                if acquired and marker.exists():
                    self._recover(marker.stem)

    def _recover(self, run_id):
        if self.result(run_id):
            self.marker(self.unresolved, run_id).unlink(missing_ok=True)
            return
        start = read(self.path(run_id, "start"))
        if start is None:
            raise ValueError(f"missing start record for run {run_id}")
        req = self.schema.request.model_validate(start["request"])
        pages = self.manifest(run_id)
        created = sum(len(page.changes) for page in pages)
        metadata = self.schema.summarize(
            req,
            None,
            [page.progress for page in pages],
            run_id=run_id,
            connector=self.instance,
            mode=req.mode,
            phase=req.phase,
            started_at=datetime.fromisoformat(start["started_at"]),
            status="partial" if pages else "failed",
            has_more=bool(pages and pages[-1].has_more),
            pages=len(pages),
            created=created,
            reused=sum(len(page.refs) for page in pages) - created,
            manifest=f"runs/{run_id}/pages",
            error={"code": "interrupted", "retryable": True},
        )
        self._finish(self.schema.event(event_id="collection.finished/" + run_id, metadata=metadata))

    def result(self, run_id):
        data = read(self.path(run_id, "final"))
        return self.schema.event.model_validate(data) if data else None

    def _record(self, by_day, *, replay):
        for day, records in by_day.items():
            path = child(self.root, "records", day + ".jsonl")
            path.parent.mkdir(mode=0o700, exist_ok=True)
            if replay and path.exists():
                for line in path.read_bytes().splitlines():
                    records.pop(SavedResource.model_validate_json(line).key, None)
            if records:
                with path.open("ab") as handle:
                    handle.writelines((record + "\n").encode() for record in records.values())

    def _apply(self, db, seq, page, *, replay=False):
        changes = set(page.changes)
        by_day = {}
        for ref in page.refs:
            key = ref.key.digest()
            if self.retired(key).exists():
                db.execute("DELETE FROM items WHERE id=?", (key,))
                continue
            record = ref.model_dump_json()
            published = ref.published_at or ref.saved_at
            db.execute(
                "INSERT OR IGNORE INTO items VALUES(?,?,?,?)",
                (key, record, ref.saved_at.timestamp(), published.timestamp()),
            )
            db.execute("INSERT OR IGNORE INTO links VALUES(?,?)", (key, page.run_id))
            if key in changes:
                day = ref.saved_at.astimezone(UTC).date().isoformat()
                by_day.setdefault(day, {})[ref.key] = record
        db.execute(
            "INSERT OR REPLACE INTO streams VALUES(?,?)", (page.stream, page.checkpoint.model_dump_json())
        )
        db.execute("INSERT INTO pages VALUES(?,?)", (seq, page.run_id))
        self._record(by_day, replay=replay)

    @contextmanager
    def index(self):
        with exclusive(self.root), closing(sqlite3.connect(child(self.root, "index.db"))) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, metadata TEXT, saved REAL, published REAL);
            CREATE INDEX IF NOT EXISTS published ON items(published);
            CREATE TABLE IF NOT EXISTS links(id TEXT,run TEXT,PRIMARY KEY(id,run));
            CREATE TABLE IF NOT EXISTS streams(name TEXT PRIMARY KEY,checkpoint TEXT);
            CREATE TABLE IF NOT EXISTS pages(seq INTEGER PRIMARY KEY,run TEXT);
            CREATE INDEX IF NOT EXISTS by_run ON pages(run);
            """)
            seq = db.execute("SELECT coalesce(max(seq),0)+1 FROM pages").fetchone()[0]
            while (doc := read(child(self.pages, f"{seq}.json"))) is not None:
                self._apply(db, seq, PageCommit.model_validate(doc), replay=True)
                seq += 1
            yield db, seq

    def _load(self, db, stream):
        row = db.execute("SELECT checkpoint FROM streams WHERE name=?", (stream,)).fetchone()
        return Checkpoint.model_validate_json(row[0]) if row else Checkpoint()

    async def load(self, stream):
        return await asyncio.to_thread(self._read_checkpoint, stream)

    def _read_checkpoint(self, stream):
        with self.index() as (db, _):
            return self._load(db, stream)

    async def commit_page(self, commit, *, expected):
        return await asyncio.to_thread(self._commit_page, commit, expected)

    def _commit_page(self, commit, expected):
        with self.index() as (db, seq):
            if self._load(db, commit.stream).generation != expected:
                raise Conflict()
            new = []
            for ref in commit.refs:
                key = ref.key.digest()
                old = self._find(db, key)
                if old and old.sha256 != ref.sha256:
                    raise Conflict()
                if not old and not self.retired(key).exists():
                    new.append(key)
            page = commit.model_copy(update={"changes": new})
            atomic(child(self.pages, f"{seq}.json"), dump(page))
            self._apply(db, seq, page)
            return page

    def manifest(self, run_id, *, offset=0, limit=-1):
        with self.index() as (db, _):
            return [
                PageCommit.model_validate(read(child(self.pages, f"{s}.json")))
                for (s,) in db.execute(
                    "SELECT seq FROM pages WHERE run=? ORDER BY seq LIMIT ? OFFSET ?", (run_id, limit, offset)
                )
            ]

    def items(self, start, end, limit, offset=0):
        with self.index() as (db, _):
            rows = db.execute(
                "SELECT metadata FROM items WHERE published>=? AND published<? ORDER BY published DESC,id LIMIT ? OFFSET ?",
                (start, end, limit, offset),
            )
            return [SavedResource.model_validate_json(row[0]) for row in rows]

    def _find(self, db, key):
        row = db.execute("SELECT metadata FROM items WHERE id=?", (key,)).fetchone()
        return SavedResource.model_validate_json(row[0]) if row else None

    def find(self, key):
        with self.index() as (db, _):
            return self._find(db, key.digest())

    async def finish(self, metadata, event):
        await asyncio.to_thread(self._finish, event)

    def _finish(self, event):
        run_id = event.metadata.run_id
        path = self.path(run_id, "final")
        with exclusive(self.root):
            if not path.exists():
                if self.schema.requires_delivery:
                    atomic(self.marker(self.outbox, run_id), {})
                atomic(path, dump(event))
            self.marker(self.unresolved, run_id).unlink(missing_ok=True)

    def receipt(self, event_id):
        return child(self.root, "receipts", content_revision(event_id) + ".json")

    def delivery(self, event_id) -> dict:
        return read(self.receipt(event_id), {"state": "pending", "attempts": 0, "next_attempt": 0})

    async def pending(self, *, limit):
        events = []
        for marker in self.outbox.glob("*.json"):
            event = self.result(marker.stem)
            if not event:
                continue
            delivery = self.delivery(event.event_id)
            if delivery["state"] != "pending":
                marker.unlink(missing_ok=True)
            elif time.time() >= delivery["next_attempt"]:
                events.append(event)
                if len(events) >= limit:
                    break
        return events

    async def delivery_failed(self, event_id, reason):
        with exclusive(self.root):
            old = self.delivery(event_id)
            if old["state"] != "pending":
                return
            count = old["attempts"] + 1
            atomic(
                self.receipt(event_id),
                {
                    "state": "dead_letter" if count >= 8 else "pending",
                    "reason": reason,
                    "attempts": count,
                    "next_attempt": time.time() + 2**count,
                },
            )

    async def acknowledge(self, event_id, receipt):
        with exclusive(self.root):
            old = self.delivery(event_id)
            if old["state"] != "delivered":
                atomic(self.receipt(event_id), {"state": "delivered", "receipt": receipt, "consumed": False})
            self.marker(self.outbox, event_id.split("/")[1]).unlink(missing_ok=True)

    def consume(self, event_id):
        with exclusive(self.root):
            old = self.delivery(event_id)
            if old["state"] == "delivered":
                atomic(self.receipt(event_id), dict(old, consumed=True))

    def retired(self, key):
        return child(self.root, "cleanup", key + ".json")

    async def claim_cleanup(self, trigger, every, interval):
        with exclusive(self.root):
            path = child(self.root, "checkpoint.json")
            state = read(path, {})
            due = schedule(state, trigger, every, interval)
            atomic(path, state)
            return due

    async def expired(self, cutoff, limit):
        with exclusive(self.root):
            records = child(self.root, "records")
            state_path = child(self.root, "checkpoint.json")
            state = read(state_path, {})
            result = []
            for file in dates(records.glob("*.jsonl"), cutoff, state):
                try:
                    data = child(records, file.name).read_bytes()
                except FileNotFoundError:
                    continue
                refs, count = read_day(data, file.name, state, cutoff, limit)
                result.extend(refs)
                limit -= count
                if not limit:
                    break
            atomic(state_path, state)
            return result

    def _can_remove(self, db, key):
        runs = list(db.execute("SELECT run FROM links WHERE id=?", (key,)))
        for (run_id,) in runs:
            if not self.path(run_id, "final").exists():
                return False
            start = read(self.path(run_id, "start"))
            if not start or (
                start["requires_delivery"]
                and not self.delivery("collection.finished/" + run_id).get("consumed")
            ):
                return False
        return bool(runs)

    async def deletable(self, key):
        with self.index() as (db, _):
            return self._can_remove(db, key)

    async def remove(self, saved, op):
        key = saved.key.digest()
        with self.index() as (db, _):
            if not self._can_remove(db, key):
                return False
            record = self.retired(key)
            atomic(record, {"status": "deleting", "saved": dump(saved)})
            if not await op.delete_if_unchanged(saved):
                record.unlink()
                return False
            atomic(record, {"status": "deleted", "saved": dump(saved)})
            db.execute("DELETE FROM items WHERE id=?", (key,))
            day = saved.saved_at.astimezone(UTC).date().isoformat()
            path = child(self.root, "records", day + ".jsonl")
            if path.exists():
                keep = [
                    line
                    for line in path.read_bytes().splitlines(keepends=True)
                    if SavedResource.model_validate_json(line).key != saved.key
                ]
                if keep:
                    atomic(path, b"".join(keep))
                else:
                    path.unlink(missing_ok=True)
            return True
