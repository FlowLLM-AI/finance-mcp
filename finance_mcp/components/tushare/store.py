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

from ...utils.dates import SHANGHAI
from ...utils.files import atomic, lock_directory, read


def key(value):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("Invalid market key")
    return value


def partition_key(dataset: str, value: str) -> str:
    """Preserve literal '!' markers that distinguish reused financial tickers."""
    from .api import API_REGISTRY

    # 00013!.HK and 00013.HK identify different issuers. US codes can also contain
    # embedded or repeated markers (PVILF!AA). Refreshes reuse the filename stem as
    # ts_code, so the query, Parquet file and lock must all keep the exact spelling.
    spec = API_REGISTRY.get(dataset)
    if spec and spec.mode == "financial" and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.!-]{0,127}", value):
        return value
    return key(value)


def partition(name, day, params):
    from .api import API_REGISTRY

    spec = API_REGISTRY.get(name)
    if spec and spec.mode == "financial" and set(params) == {"ts_code"}:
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

    def checked(self, *parts):
        path = self.root.joinpath(*parts)
        if path.resolve() != path or not path.is_relative_to(self.root):
            raise ValueError("Unsafe market path")
        return path

    def observe(self, started, result):
        folder = self.checked(".observations")
        event = {"started": started, "finished": datetime.now(SHANGHAI).isoformat(), **result}
        event.pop("params", None)
        with lock_directory(folder):
            path = self.checked(".observations", started[:10] + ".jsonl")
            with path.open("a", encoding="utf-8") as stream:
                print(json.dumps(event, ensure_ascii=False), file=stream)

    def file(self, dataset, day="static"):
        from .api import API_REGISTRY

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

    def publish(self, dataset, day, frame, *, started=None, **details) -> dict:
        if frame.empty:
            raise ValueError("Empty partition")
        path = self.file(dataset, day)
        state = self.state(dataset, day)
        data = frame.to_parquet(index=False, compression="zstd")
        revision = hashlib.sha256(data).hexdigest()
        now = datetime.now(SHANGHAI)
        with lock_directory(state):
            previous = self.info(dataset, day) or {}
            if started and previous.get("started", "") > started:
                raise ValueError("Superseded batch")
            old = digest(path)
            changed = old != revision
            if previous and self.track_revisions(dataset, str(day)):
                if old != previous["revision"]:
                    raise ValueError("Previous quote revision is missing or corrupt")
                if changed:
                    from .api import API_REGISTRY
                    from .quality.revisions import compare_quotes

                    # The publication lock pins the actual predecessor until both
                    # files are replaced. Re-entering pinned_path would deadlock.
                    keys = list(API_REGISTRY[dataset].sort_fields)
                    details["refresh"] = compare_quotes(path, frame, keys, old)
                elif "refresh" in previous:
                    details["refresh"] = previous["refresh"]
            info = dict(
                dataset=dataset,
                day=str(day),
                rows=len(frame),
                revision=revision,
                started=started or now.isoformat(),
                observed_at=now.isoformat(),
                **details,
            )
            # Keep the previous inode available until both replacements succeed.
            rollback = state / "previous.parquet"
            if changed and old:
                rollback.unlink(missing_ok=True)
                os.link(path, rollback)
            try:
                if changed:
                    atomic(path, data)
                atomic(state / "info.json", info)
            except OSError:
                if changed and old:
                    os.replace(rollback, path)
                    rollback.unlink(missing_ok=True)
                elif changed:
                    path.unlink(missing_ok=True)
                raise
            if changed and old:
                if old == previous.get("revision") and self.keep_history(dataset):
                    stamp = now.strftime("%Y%m%d%H%M%S%f")
                    os.replace(rollback, path.with_suffix(f".before-{stamp}-{old[:8]}.parquet"))
                    for backup in sorted(path.parent.glob(f"{path.stem}.before-*.parquet"))[:-6]:
                        backup.unlink()
                else:
                    rollback.unlink()
            return dict(info, changed=changed)

    @staticmethod
    def track_revisions(dataset, day):
        from .quality.partition import supports_quality

        return supports_quality(dataset, day) or (
            dataset == "us_adjfactor" and len(day) == 8 and day.isdigit()
        )

    @staticmethod
    def keep_history(dataset):
        from .api import API_REGISTRY

        spec = API_REGISTRY.get(source(dataset))
        return not spec or spec.mode not in {"financial", "mins", "realtime"}

    def info(self, dataset, day="static"):
        return read(self.state(dataset, day) / "info.json")

    def resolve(self, dataset, day, revision):
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
            raise ValueError(f"Invalid revision for {dataset}/{day}")
        path = self.file(dataset, day)
        if digest(path) == revision:
            return path
        rollback = self.state(dataset, day) / "previous.parquet"
        if digest(rollback) == revision:
            return rollback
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


def minute_amount(dataset, frame):
    """Keep minute snapshots stackable even when every turnover in a slot is integral."""
    import polars as pl

    if "amount" not in frame or source(dataset) not in {
        "stk_mins",
        "etf_mins",
        "stk_mins_1min",
        "etf_mins_1min",
        "rt_min",
        "rt_etf_min",
        "rt_min_daily",
        "rt_etf_min_daily",
    }:
        return frame
    # The 14:59 files on 2026-12-23 used Int64 while the rest used Float64.
    # Reject unsafe casts and leave the raw Parquet and its digest untouched.
    amount = frame["amount"]
    if amount.dtype.is_integer() and ((amount.min() or 0) < -(2**53) or (amount.max() or 0) > 2**53):
        raise ValueError("Minute amount exceeds exact Float64 integer range")
    return frame.with_columns(pl.col("amount").cast(pl.Float64))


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
            return minute_amount(dataset, pl.read_parquet(path, columns=columns))
