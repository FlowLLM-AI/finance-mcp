"""Content-addressed Parquet partitions with a single atomic publication point."""

import hashlib
import json
import re
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

from ..utils.files import atomic, lock_directory, read


def key(value):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("Invalid market key")
    return value


class Market:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def folder(self, dataset, day):
        folder = self.root / key(dataset) / key(str(day))
        if folder.resolve() != folder:
            raise ValueError("Unsafe market path")
        return folder

    def publish(self, dataset, day, frame, **details):
        if frame.empty:
            raise ValueError("Empty partition")
        folder = self.folder(dataset, day)
        data = frame.to_parquet(index=False, compression="zstd")
        revision = hashlib.sha256(data).hexdigest()
        with lock_directory(folder):
            previous = read(folder / "latest.json", {})
            if previous.get("revision") == revision and self.verify(folder, revision):
                return dict(previous, changed=False)
            atomic(folder / f"{revision}.parquet", data)
            info = dict(
                dataset=dataset,
                day=str(day),
                rows=len(frame),
                revision=revision,
                observed_at=datetime.now(UTC).isoformat(),
                **details,
            )
            atomic(folder / "latest.json", info)
            return dict(info, changed=True)

    @staticmethod
    def verify(folder, revision):
        path = folder / f"{key(revision)}.parquet"
        return (
            path.is_file()
            and not path.is_symlink()
            and hashlib.sha256(path.read_bytes()).hexdigest() == revision
        )

    def info(self, dataset, day="static"):
        return read(self.folder(dataset, day) / "latest.json")

    def days(self, dataset, start="00000000", end="99999999"):
        root = self.folder(dataset, "static").parent
        return sorted(
            p.parent.name
            for p in root.glob("????????/latest.json")
            if str(start) <= p.parent.name <= str(end) and p.parent.name.isdigit()
        )

    def snapshot(self, names, start="00000000", end="99999999"):
        partitions = {}
        for name in names:
            days = ["static"] if self.info(name) else self.days(name, start, end)
            if not days:
                raise FileNotFoundError(f"No published data for {name}")
            partitions[name] = {}
            for d in days:
                info = self.info(name, d)
                if not info:
                    raise FileNotFoundError(f"Missing partition {name}/{d}")
                partitions[name][d] = info["revision"]
        return Snapshot(self.root, partitions)


class Snapshot(Market):
    """Pin once per run. A later correction cannot change these inputs."""

    def __init__(self, root, partitions):
        super().__init__(root)
        self.partitions = partitions

    @cached_property
    def version(self):
        return hashlib.sha256(json.dumps(self.partitions, sort_keys=True).encode()).hexdigest()

    def path(self, dataset, day="static"):
        rev = self.partitions[dataset][str(day)]
        folder = self.folder(dataset, day)
        if not self.verify(folder, rev):
            raise ValueError(f"Corrupt partition {dataset}/{day}")
        return folder / f"{rev}.parquet"

    def table(self, dataset, day="static", columns=None):
        import polars as pl

        return pl.read_parquet(self.path(dataset, day), columns=columns)
