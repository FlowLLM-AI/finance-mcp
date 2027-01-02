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


def _instant(value):
    try:
        instant = datetime.fromisoformat(value) if isinstance(value, str) else value
    except ValueError as exc:
        raise ValueError("Expected a timestamp with a time zone") from exc
    if not isinstance(instant, datetime) or instant.utcoffset() is None:
        raise ValueError("Expected a timestamp with a time zone")
    return instant.astimezone(SHANGHAI)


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

    def metadata(self, dataset, day="static"):
        """The only commit point for a partition is its adjacent JSON index."""
        from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

        name, part = key(dataset), partition_key(dataset, str(day))
        api = source(name)
        spec = API_REGISTRY.get(api)
        if spec and spec.mode == "static" and part == "static":
            return self.checked(spec.market, f"{name}.json")
        if spec and spec.mode == "financial" and not re.search(r"-[a-f0-9]{16}$", part):
            return self.checked(spec.market, name, f"{part}.json")
        if spec and re.fullmatch(r"\d{8}", part):
            if spec.mode == "realtime" and name != api:
                window = name.rsplit("_", 1)[1]
                return self.checked(spec.market, "realtime", part, api, f"{window}.json")
            if spec.mode in {"daily", "mins"}:
                return self.checked(spec.market, part[:4], part, f"{name}.json")
        return self.checked("queries", name, f"{part}.json")

    def version_path(self, dataset, day, revision):
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
            raise ValueError(f"Invalid revision for {dataset}/{day}")
        return self.metadata(dataset, day).with_suffix(f".{revision}.parquet")

    def file(self, dataset, day="static"):
        info = self.info(dataset, day)
        if not info:
            raise FileNotFoundError(f"Unpublished partition {dataset}/{day}")
        return self.resolve(dataset, day, info["revision"])

    def has_files(self, dataset, day):
        """Do not treat an interrupted first publication as an untouched partition."""
        index = self.metadata(dataset, day)
        return index.exists() or any(index.parent.glob(f"{index.stem}.*.parquet"))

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

        if {
            "dataset",
            "day",
            "revision",
            "rows",
            "published_at",
            "observed_at",
            "unavailable",
            "changed",
        } & details.keys():
            raise ValueError("Reserved publication fields")
        if frame.empty:
            raise ValueError("Empty partition")
        started_at = _instant(started) if started is not None else None
        if started_at is not None:
            started = started_at.isoformat()
        index = self.metadata(dataset, day)
        state = self.state(dataset, day)
        spec = API_REGISTRY.get(source(dataset))
        if spec and spec.minute_bars and "amount" in frame:
            frame = _minute_turnover(frame)
        data = frame.to_parquet(index=False, compression="zstd")
        revision = hashlib.sha256(data).hexdigest()
        with lock_directory(state):
            doc = read(index)
            previous = self._select(doc, dataset, day, None) or {}
            old = previous.get("revision")
            if create_only and previous:
                raise ValueError(f"Partition already exists for {dataset}/{day}")
            if expected_revision is not None and old != expected_revision:
                raise ValueError(f"Changed predecessor for {dataset}/{day}")
            if started_at and previous.get("started") and started_at < _instant(previous["started"]):
                raise ValueError("Superseded batch")
            path = self.version_path(dataset, day, old or revision)
            if previous and (not old or digest(path) != old):
                raise ValueError(f"Missing or corrupt prior partition {dataset}/{day}")
            if full_refresh and spec and spec.preserve_keys and old and old != revision:
                candidate = reconcile_replacement(
                    path,
                    frame,
                    spec,
                    details,
                    store=self,
                    previous=previous,
                    as_of=(started or datetime.now(SHANGHAI).isoformat())[:10].replace("-", ""),
                )
                if candidate is not frame:
                    frame = candidate
                    data = frame.to_parquet(index=False, compression="zstd")
                    revision = hashlib.sha256(data).hexdigest()

            revision = review_revision(
                path, frame, spec, str(day), previous, revision, details, full_refresh=full_refresh
            )
            if revision != old:
                target = self.version_path(dataset, day, revision)
                if target.exists() or target.is_symlink():
                    if digest(target) != revision:
                        raise ValueError(f"Corrupt stored revision for {dataset}/{day}")
                else:
                    atomic(target, data)

            now = datetime.now(SHANGHAI).isoformat(timespec="microseconds")
            entry = dict(details, revision=revision, rows=len(frame))
            history = list(doc["history"]) if doc else []
            if history and _instant(now) < max(
                _instant(history[-1]["published_at"]), _instant(previous["observed_at"])
            ):
                raise ValueError("Publication clock moved backwards")
            # A new repair or quality decision can change visibility without changing the bytes.
            if old != revision or any(previous.get(k) != entry.get(k) for k in ("repair", "status")):
                history.append(dict(entry, published_at=now))
            record = {**(doc or {}), "history": history, "started": started or now, "observed_at": now}
            record.pop("observation", None)
            if entry != {k: v for k, v in history[-1].items() if k != "published_at"}:
                record["observation"] = details
            try:
                atomic(index, record)
            except OSError:
                # A directory sync can fail after the index rename. Only roll back our own commit.
                if read(index) == record:
                    if doc is None:
                        index.unlink()
                    else:
                        atomic(index, doc)
                raise
            return dict(self._select(record, dataset, day, None) or {}, changed=old != revision)

    @staticmethod
    def _select(doc, dataset, day, cutoff):
        if doc is None:
            return None
        if not isinstance(doc, dict) or not doc.get("history"):
            raise ValueError(f"Invalid publication index for {dataset}/{day}")
        for entry in reversed(doc["history"]):
            if cutoff is not None and _instant(entry["published_at"]) > cutoff:
                continue
            if entry.get("unavailable"):
                raise FileNotFoundError(f"Unavailable historical revision for {dataset}/{day}")
            info = dict(entry, dataset=dataset, day=str(day))
            if cutoff is None:
                if "observation" in doc:
                    info = dict(
                        doc["observation"],
                        **{k: info[k] for k in ("dataset", "day", "revision", "rows", "published_at")},
                    )
                info.update(started=doc["started"], observed_at=doc["observed_at"])
            else:
                info.update(started=entry["published_at"], observed_at=entry["published_at"])
            return info
        return None

    def info(self, dataset, day="static", *, as_of=None):
        return self._select(
            read(self.metadata(dataset, day)), dataset, day, _instant(as_of) if as_of is not None else None
        )

    def resolve(self, dataset, day, revision):
        path = self.version_path(dataset, day, revision)
        doc = read(self.metadata(dataset, day)) or {}
        recorded = any(
            e["revision"] == revision and not e.get("unavailable")
            for group in ("history", "unverified")
            for e in doc.get(group, [])
        )
        if not recorded or digest(path) != revision:
            raise ValueError(f"Corrupt or unavailable partition {dataset}/{day}")
        return path

    @contextmanager
    def pinned_path(self, dataset, day, revision):
        """Published versions are immutable, so a reader does not block collection."""
        yield self.resolve(dataset, day, revision)

    def days(self, dataset, start="00000000", end="99999999"):
        """Discover committed dates only. Ignore data files left before an interrupted commit."""
        lo, hi = str(start), str(end)
        if lo == hi and re.fullmatch(r"[0-9]{8}", lo):
            return [lo] if self.metadata(dataset, lo).is_file() else []
        example = self.metadata(dataset, "00000000")
        if example.parent.name == "00000000":
            market = example.parents[2]
            dates = (
                p.name
                for year in market.glob("[0-9][0-9][0-9][0-9]")
                if lo[:4] <= year.name <= hi[:4]
                for p in year.glob("????????")
                if lo <= p.name <= hi
            )
        elif example.parent.parent.name == "00000000":
            dates = (p.name for p in example.parents[2].glob("????????"))
        else:
            dates = (p.stem for p in example.parent.glob("????????.json"))
        return sorted(
            d for d in dates if d.isdigit() and lo <= d <= hi and self.metadata(dataset, d).is_file()
        )

    def snapshot(self, names, start="00000000", end="99999999", *, as_of=None, allow_conflicts=False):
        """Pin the latest publication of each partition available by an optional aware cutoff."""
        cutoff = _instant(as_of) if as_of is not None else None
        partitions = {}
        for name in names:
            dates = ["static"] if self.metadata(name).is_file() else self.days(name, start, end)
            revisions = {}
            for day in dates:
                info = self._select(read(self.metadata(name, day)), name, day, cutoff)
                if info is None:
                    if cutoff is None:
                        raise FileNotFoundError(f"Missing partition {name}/{day}")
                    continue
                if info.get("status") == "conflicted" and not allow_conflicts:
                    raise ValueError(
                        f"Conflicting records in {name}/{day}. Use allow_conflicts=True for raw rows."
                    )
                revisions[day] = info["revision"]
            if not revisions:
                raise FileNotFoundError(f"No published data for {name}")
            partitions[name] = revisions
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
    """Read an immutable selection of published revisions."""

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
