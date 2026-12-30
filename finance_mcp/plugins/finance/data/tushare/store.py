"""Local Parquet publication and revision-pinned reads. No application or network dependencies."""

import errno
import fcntl
import hashlib
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime
from functools import cached_property
from pathlib import Path

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.core.files import atomic, checked, lock_directory, read

from ..observations import observe


def key(value):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("Invalid market key")
    return value


def partition_key(dataset: str, value: str) -> str:
    """Preserve literal '!' markers that distinguish reused financial tickers."""
    from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

    # 00013!.HK and 00013.HK identify different issuers. US codes can also contain
    # embedded or repeated markers (PVILF!AA). Refreshes reuse the filename stem as
    # ts_code, so the query, Parquet file and lock must all keep the exact spelling.
    spec = API_REGISTRY.get(dataset)
    if spec and spec.mode == "financial" and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.!-]{0,127}", value):
        return value
    return key(value)


def partition(name, day, params):
    from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY, is_financial_history

    spec = API_REGISTRY.get(name)
    if is_financial_history(spec, params):
        if not isinstance(params["ts_code"], str):
            raise ValueError("Financial downloads require one ts_code")
        return partition_key(name, params["ts_code"])
    base = "static" if spec and spec.mode == "static" else day
    if not params:
        return base
    suffix = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    return f"{base}-{suffix}"


def source(name: str) -> str:
    """Resolve saved frequency and window names to the permission-bearing API."""
    return (
        name.rsplit("_", 1)[0]
        if re.fullmatch(r"(?:stk|etf)_mins_(?:5|15)min|rt(?:_etf)?_min(?:_daily)?_\d{4}", name)
        else name
    )


def digest(path):
    if path.is_symlink() or not path.is_file():
        return None
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Market:
    def __init__(self, root):
        self.root = Path(root).resolve()

    @classmethod
    def from_resource(cls, resource: Path):
        return cls(checked(resource, "tushare"))

    def checked(self, *parts):
        path = self.root.joinpath(*parts)
        if path.resolve() != path or not path.is_relative_to(self.root):
            raise ValueError("Unsafe market path")
        return path

    def observe(self, started, result):
        observe(self.root, started, result)

    def file(self, dataset, day="static"):
        from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

        name, partition = key(dataset), partition_key(dataset, str(day))
        api = source(name)
        spec = API_REGISTRY.get(api)
        if spec and spec.mode == "static" and partition == "static":
            return self.checked(spec.market, f"{name}.parquet")
        if spec and spec.mode == "financial" and not re.search(r"-[a-f0-9]{16}$", partition):
            return self.checked(spec.market, name, f"{partition}.parquet")
        if spec and re.fullmatch(r"\d{8}", partition):
            if spec.mode == "realtime" and name != api:
                # Only scheduled windows belong in the shared live archive.
                window = name.rsplit("_", 1)[1]
                return self.checked(spec.market, "realtime", partition, api, f"{window}.parquet")
            if spec.mode in {"daily", "mins"}:
                return self.checked(spec.market, partition[:4], partition, f"{name}.parquet")
        return self.checked("queries", name, f"{partition}.parquet")

    def state(self, dataset, day):
        return self.checked(".state", key(dataset), partition_key(dataset, str(day)))

    @contextmanager
    def claim(self, dataset, day):
        """Avoid concurrent downloads of the same partition across workers."""
        root = self.state(dataset, day) / "active"
        root.mkdir(parents=True, exist_ok=True)
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("Partition already being downloaded") from exc
            yield
        finally:
            os.close(fd)

    @staticmethod
    def clear_pending(marker):
        marker.unlink(missing_ok=True)
        try:
            marker.parent.rmdir()
        except OSError as exc:
            # Other datasets can be downloading the same day.
            if exc.errno not in {errno.ENOENT, errno.ENOTEMPTY}:
                raise

    def publish(
        self,
        dataset,
        day,
        frame,
        *,
        started=None,
        full_refresh=False,
        expected_revision=None,
        create_only=False,
        **details,
    ) -> dict:
        """Check the pinned predecessor, then commit the data and its metadata together."""
        from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

        from .quality.revisions import reconcile_replacement, review_revision

        if frame.empty:
            raise ValueError("Empty partition")
        path = self.file(dataset, day)
        state = self.state(dataset, day)
        spec = API_REGISTRY.get(source(dataset))
        if spec and spec.minute_bars and "amount" in frame:
            frame = _minute_turnover(frame)
        data = frame.to_parquet(index=False, compression="zstd")
        revision = hashlib.sha256(data).hexdigest()
        now = datetime.now(SHANGHAI)
        backups = spec.backups if spec else 6
        with lock_directory(state):
            old, previous = self._recover(path, state, backups)
            if create_only and (old or previous):
                raise ValueError(f"Partition already exists for {dataset}/{day}")
            if expected_revision is not None and old != expected_revision:
                raise ValueError(f"Changed predecessor for {dataset}/{day}")
            if started and previous.get("started", "") > started:
                raise ValueError("Superseded batch")
            if old != previous.get("revision") or (previous and not old):
                raise ValueError(f"Missing or corrupt prior partition {dataset}/{day}")

            if full_refresh and spec and spec.preserve_keys and old and old != revision:
                candidate = reconcile_replacement(
                    path,
                    frame,
                    spec,
                    details,
                    store=self,
                    previous=previous,
                    as_of=(started or now.isoformat())[:10].replace("-", ""),
                )
                if candidate is not frame:
                    frame = candidate
                    data = frame.to_parquet(index=False, compression="zstd")
                    revision = hashlib.sha256(data).hexdigest()

            revision, archive = review_revision(
                path, frame, spec, str(day), previous, revision, details, full_refresh=full_refresh
            )
            if archive:
                self._archive_repair(path, state, old, previous)
            info = dict(
                dataset=dataset,
                day=str(day),
                rows=len(frame),
                revision=revision,
                started=started or now.isoformat(),
                observed_at=now.isoformat(),
                **details,
            )
            if old == revision:
                atomic(state / "info.json", info)
                return dict(info, changed=False)

            self._replace(path, state, data, info, previous, backups)
            return dict(info, changed=True)

    @staticmethod
    def _replace(path, state, data, info, previous, backups):
        """Publish metadata last. Keep both old files until their replacements are durable."""
        rollback = state / "previous.parquet"
        journal = state / "publishing.json"
        old = previous.get("revision")
        if old:
            rollback.unlink(missing_ok=True)
            os.link(path, rollback)
        atomic(journal, previous or {"creating": info["revision"]})
        try:
            atomic(path, data)
            atomic(state / "info.json", info)
        except (OSError, TypeError, ValueError):
            # Directory fsync can fail *after* either rename has become visible.
            if old:
                os.replace(rollback, path)
                rollback.unlink(missing_ok=True)
                os.replace(journal, state / "info.json")
            else:
                path.unlink(missing_ok=True)
                (state / "info.json").unlink(missing_ok=True)
                journal.unlink()
            raise
        if old:
            Market._retain(path, rollback, old, info, backups)
        journal.unlink()

    @staticmethod
    def _recover(path, state, backups):
        """Finish an interrupted swap under the partition lock, never adopt unverified bytes."""
        current = digest(path)
        metadata = state / "info.json"
        info = read(metadata) or {}
        journal = state / "publishing.json"
        pending = read(journal)
        if not pending:
            return current, info
        old = pending.get("revision")
        rollback = state / "previous.parquet"
        if current == info.get("revision"):
            # The transaction either committed or stopped before replacing data.
            if old and current != old and rollback.exists():
                if digest(rollback) != old:
                    raise ValueError("Corrupt rollback file")
                Market._retain(path, rollback, old, info, backups)
            else:
                rollback.unlink(missing_ok=True)
        elif current == old:
            # The rollback itself stopped between restoring the data and metadata.
            if old:
                os.replace(journal, metadata)
                return current, pending
            if info.get("revision") != pending.get("creating"):
                raise ValueError("Unexpected first publication")
            metadata.unlink()
            info = {}
        elif old and info.get("revision") == old and digest(rollback) == old:
            os.replace(rollback, path)
            current = old
        elif not old and not info and current == pending.get("creating"):
            path.unlink()
            current = None
        else:
            raise ValueError("Cannot recover interrupted publication")
        journal.unlink()
        return current, info

    @staticmethod
    def _retain(path, rollback, old, info, backups):
        if not backups:
            rollback.unlink()
        elif backups == 1:
            # The financial scheduler enumerates *.parquet as ticker names.
            os.replace(rollback, rollback.with_name("retained.parquet"))
        else:
            stamp = datetime.fromisoformat(info["observed_at"]).strftime("%Y%m%d%H%M%S%f")
            os.replace(rollback, path.with_suffix(f".before-{stamp}-{old[:8]}.parquet"))
            for backup in sorted(path.parent.glob(f"{path.stem}.before-*.parquet"))[:-backups]:
                backup.unlink()

    def _archive_repair(self, path, state, revision, previous):
        folder = self.checked(state, "repairs")
        folder.mkdir(exist_ok=True)
        saved = folder / f"{revision}.parquet"
        if not saved.exists():
            os.link(path, saved)
        elif digest(saved) != revision:
            raise ValueError("Corrupt archived repair")
        # Identical repaired bytes can have different provenance. Retries of the
        # same event are idempotent, a later repair gets its own metadata.
        event = hashlib.sha256(json.dumps(previous, sort_keys=True).encode()).hexdigest()
        record = self.checked(folder, revision, f"{event}.json")
        if not record.exists():
            atomic(record, previous)

    def info(self, dataset, day="static"):
        return read(self.state(dataset, day) / "info.json")

    def resolve(self, dataset, day, revision):
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
            raise ValueError(f"Invalid revision for {dataset}/{day}")
        path = self.file(dataset, day)
        if digest(path) == revision:
            return path
        state = self.state(dataset, day)
        for candidate in (
            state / "previous.parquet",
            state / "retained.parquet",
            self.checked(state, "repairs", f"{revision}.parquet"),
        ):
            if digest(candidate) == revision:
                return candidate
        for backup in path.parent.glob(f"{path.stem}.before-*-{revision[:8]}.parquet"):
            if digest(backup) == revision:
                return backup
        raise ValueError(f"Corrupt or expired partition {dataset}/{day}")

    @contextmanager
    def pinned_path(self, dataset, day, revision):
        """Keep the resolved file in place until the reader finishes."""
        with lock_directory(self.state(dataset, day)):
            yield self.resolve(dataset, day, revision)

    def days(self, dataset, start="00000000", end="99999999"):
        if str(start) == str(end) and re.fullmatch(r"[0-9]{8}", str(start)):
            return [str(start)] if self.info(dataset, start) else []
        root = self.state(dataset, "static").parent
        return sorted(
            p.parent.name
            for p in root.glob("????????/info.json")
            if str(start) <= p.parent.name <= str(end) and p.parent.name.isdigit()
        )

    def snapshot(self, names, start="00000000", end="99999999", *, allow_conflicts=False):
        partitions = {}
        for name in names:
            days = ["static"] if self.info(name) else self.days(name, start, end)
            if not days:
                raise FileNotFoundError(f"No published data for {name}")
            partitions[name] = {}
            for day in days:
                info = self.info(name, day)
                if not info:
                    raise FileNotFoundError(f"Missing partition {name}/{day}")
                if info.get("status") == "conflicted" and not allow_conflicts:
                    raise ValueError(
                        f"Conflicting records in {name}/{day}. Use allow_conflicts=True for raw rows."
                    )
                partitions[name][day] = info["revision"]
        return Snapshot(self.root, partitions)


def _minute_turnover(frame):
    """Store one physical type even when the entire window has zero turnover."""
    from pandas.api.types import is_float_dtype, is_integer_dtype

    amount = frame["amount"]
    if amount.dtype == "float64":
        return frame
    if is_integer_dtype(amount.dtype):
        if ((amount < -(2**53)) | (amount > 2**53)).any():
            raise ValueError("Minute amount exceeds exact Float64 integer range")
    elif not is_float_dtype(amount.dtype):
        raise ValueError("Expected numeric minute amount")
    return frame.assign(amount=amount.astype("float64"))


class Snapshot(Market):
    """Resolve the pinned revision or fail if retention has expired."""

    def __init__(self, root, partitions):
        super().__init__(root)
        self.partitions = partitions

    @cached_property
    def version(self):
        return hashlib.sha256(json.dumps(self.partitions, sort_keys=True).encode()).hexdigest()

    def path(self, dataset, day="static"):
        return self.resolve(dataset, day, self.partitions[dataset][str(day)])

    def table(self, dataset, day="static", columns=None):
        import polars as pl

        with self.pinned_path(dataset, day, self.partitions[dataset][str(day)]) as path:
            return pl.read_parquet(path, columns=columns)
