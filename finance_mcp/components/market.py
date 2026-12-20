"""Market series. The public range is independent of the physical file boundaries."""

import hashlib
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from flowllm import FlowError

from ..utils.files import atomic, lock_directory, read
from ..utils.http import ProviderError
from .collection import SHANGHAI, checked

DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Dataset:
    symbols: tuple[str, ...]
    frequency: str
    unit: str
    key: str
    zone: str
    live: bool = False


CATALOG = {
    "binance_1min": Dataset(("BTCUSDT",), "1m", "quote asset", "open_time", "UTC"),
    "binance_daily": Dataset(("BTCUSDT",), "1d", "quote asset", "open_time", "Asia/Shanghai", True),
    "wti_daily": Dataset(("WTI",), "1d", "USD/barrel", "trade_date", "observation date"),
    "metals_daily": Dataset(("XAU", "XAG"), "1d", "USD/oz", "trade_date", "UTC"),
    "metals_spot": Dataset(("XAU", "XAG"), "spot", "USD/oz", "quoted_at", "UTC", True),
}


def as_day(value):
    return value.date() if isinstance(value, datetime) else value


def compact(values, step):
    """Turn ordered missing dates/minutes into half-open intervals."""
    groups = []
    for point in values:
        if not groups or groups[-1][1] != point:
            groups.append([point, point + step])
        else:
            groups[-1][1] += step
    return groups


def parquet(rows, zone):
    import pyarrow as pa
    import pyarrow.parquet as pq

    types = {"trade_date": pa.date32(), "trade_count": pa.int64(), "quoted_at": pa.timestamp("us", tz="UTC")}
    if "open_time" in rows[0]:
        types["open_time"] = pa.timestamp("ms", tz=zone)
    schema = pa.schema([(key, types.get(key, pa.decimal128(38, 16))) for key in rows[0]])
    buf = pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), buf, compression="zstd")
    return buf.getvalue().to_pybytes()


def serialize(row):
    return {
        k: v.isoformat() if isinstance(v, date) else str(v) if isinstance(v, Decimal) else v
        for k, v in row.items()
    }


class Series:
    def __init__(self, root: Path, dataset: str, symbol: str):
        self.root, self.dataset, self.symbol = root, dataset, symbol
        self.spec = CATALOG[dataset]
        self.daily = self.spec.frequency == "1d"
        self.minute = self.spec.frequency == "1m"
        self.key = self.spec.key
        self.zone = SHANGHAI if self.spec.zone == "Asia/Shanghai" else UTC
        self.folder = checked(root, dataset, symbol)
        self.state = checked(root, ".state", dataset, symbol)
        self.pending = checked(root, ".pending", dataset, symbol + ".json")

    def partition(self, day):
        return day.strftime("%Y" if self.daily else "%Y/%Y%m%d")

    def paths(self, part):
        return checked(self.folder, part + ".parquet"), checked(self.state, part, "info.json")

    def latest(self):
        pattern = "????.parquet" if self.daily else "????/????????.parquet"
        path = max(self.folder.glob(pattern), default=None)
        if path is None:
            return None
        part = path.relative_to(self.folder).with_suffix("").as_posix()
        with lock_directory(self.folder):
            _, info = self.paths(part)
            if checked(info.parent, "next.json").exists():
                _, meta, _ = self._load(part)
            else:
                meta = read(info, {})
        stamp = meta.get("last")
        if not stamp:
            return None
        return date.fromisoformat(stamp) if self.key == "trade_date" else datetime.fromisoformat(stamp)

    def _load(self, part, *, recover=False):
        import pyarrow.parquet as pq

        path, info = self.paths(part)
        meta = read(info, {})
        if not path.exists():
            return [], meta, not meta
        data = path.read_bytes()
        revision = hashlib.sha256(data).hexdigest()
        # A stopped writer may have replaced the Parquet file but not its metadata.
        # Readers can use the staged digest without writing. Only a writer finalizes it.
        staged = checked(info.parent, "next.json")
        if staged.exists():
            candidate = read(staged, {})
            if candidate.get("revision") == revision:
                meta = candidate
                if recover:
                    atomic(info, meta)
            if recover:
                staged.unlink()
        if revision != meta.get("revision"):
            return [], meta or {"damaged": True}, False
        try:
            return pq.read_table(BytesIO(data)).to_pylist(), meta, True
        except (OSError, ValueError):
            return [], meta or {"damaged": True}, False

    def publish(self, records):
        groups = defaultdict(dict)
        for row in records:
            key = row[self.key]
            group = groups[self.partition(as_day(key))]
            if key in group:
                raise ProviderError("duplicate_quote")
            group[key] = row
        files, versions = [], {}
        inserted = updated = 0
        with lock_directory(self.folder):
            for part, batch in groups.items():
                path, info = self.paths(part)
                previous, meta, valid = self._load(part, recover=True)
                old = {r[self.key]: r for r in previous}
                if not valid and not (self.minute and len(batch) == 1440):
                    raise FlowError("damaged_partition")
                added = len(batch.keys() - old.keys())
                edits = sum(old[k] != batch[k] for k in old.keys() & batch.keys())
                inserted += added
                updated += edits
                if not added and not edits and valid:
                    versions[part] = meta["revision"]
                    continue
                old.update(batch)
                rows = [old[k] for k in sorted(old)]
                data = parquet(rows, self.spec.zone)
                versions[part] = hashlib.sha256(data).hexdigest()
                if self.daily and edits and valid:
                    folder = checked(info.parent, "revisions")
                    atomic(checked(folder, meta["revision"] + ".parquet"), path.read_bytes())
                    for backup in sorted(folder.glob("*.parquet"), key=lambda p: p.stat().st_mtime_ns)[:-6]:
                        backup.unlink()
                metadata = {
                    "revision": versions[part],
                    "rows": len(rows),
                    "first": rows[0][self.key].isoformat(),
                    "last": rows[-1][self.key].isoformat(),
                }
                staged = checked(info.parent, "next.json")
                atomic(staged, metadata)
                atomic(path, data)
                atomic(info, metadata)
                staged.unlink()
                files.append(path.relative_to(self.root).as_posix())
        return {
            "rows": len(records),
            "inserted": inserted,
            "updated": updated,
            "unchanged": len(records) - inserted - updated,
            "files": files,
            "versions": versions,
        }

    def scan(self, start, end, *, verify=False):
        """Yield one day at a time, decoding each year file only once."""
        available = self.folder.exists()
        by_day = defaultdict(list)
        previous = None
        valid, meta = False, {}
        day = start.date()
        while day < end.date() or (day == end.date() and end.time() != datetime.min.time()):
            part = self.partition(day)
            if part != previous:
                previous = part
                by_day = defaultdict(list)
                if available:
                    with lock_directory(self.folder):
                        rows, meta, valid = self._load(part)
                    if not valid and not verify:
                        raise FlowError("damaged_partition")
                    for row in rows if valid else []:
                        key = row[self.key]
                        if isinstance(key, datetime) and not start <= key < end:
                            continue
                        by_day[as_day(key)].append(row)
                else:
                    _, info = self.paths(part)
                    meta = read(info, {})
                    if meta and not verify:
                        raise FlowError("damaged_partition")
            yield day, by_day[day], part, meta, valid
            day += DAY

    def query(self, start, end, req):
        items, versions = [], {}
        count = 0
        for _, rows, part, meta, _ in self.scan(start, end):
            if rows:
                versions[part] = meta["revision"]
            for row in rows:
                count += 1
                if count <= req.offset:
                    continue
                if req.columns:
                    row = {k: row[k] for k in req.columns}
                items.append(serialize(row))
                if len(items) == req.limit:
                    return {"rows": items, "versions": versions}
        return {"rows": items, "versions": versions}

    def coverage(self, start, end):
        days = []
        for day, rows, _, meta, valid in self.scan(start, end, verify=True):
            keys = [row[self.key] for row in rows]
            unique = set(keys)
            missing = []
            expected = None
            if self.minute:
                left = datetime.combine(day, datetime.min.time(), UTC)
                first, stop = max(start, left), min(end, left + DAY)
                expected = (stop - first) // MINUTE
                missing = compact(
                    (first + i * MINUTE for i in range(expected) if first + i * MINUTE not in unique), MINUTE
                )
            elif self.dataset == "binance_daily":
                expected = 1
                if not rows:
                    missing = [[day, day + DAY]]
            status = "available" if rows else "unknown"
            if expected is not None:
                status = "complete" if not missing and len(unique) == expected == len(rows) else "missing"
            if not valid and (meta or rows):
                status = "damaged"
            days.append(
                {
                    "day": day.isoformat(),
                    "status": status,
                    "expected": expected,
                    "rows": len(rows),
                    "duplicates": len(rows) - len(unique),
                    "verified": bool(valid and meta),
                    "last": max(unique).isoformat() if unique else None,
                    "missing": [[a.isoformat(), b.isoformat()] for a, b in missing],
                }
            )
        return {
            "days": days,
            "complete": bool(days) and all(d["status"] == "complete" for d in days)
            if self.dataset.startswith("binance_")
            else None,
        }

    def mark(self, start: datetime, end: datetime, failed: bool):
        """Add or subtract a retry window, keeping disjoint intervals in order."""
        windows = self.windows()
        if failed:
            windows.append((start, end))
        merged = []
        for a, b in sorted(windows):
            if not failed and a < end and b > start:
                if a < start:
                    merged.append([a, start])
                if end < b:
                    merged.append([end, b])
            elif merged and a <= merged[-1][1]:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        if merged:
            atomic(self.pending, [[a.isoformat(), b.isoformat()] for a, b in merged])
        else:
            self.pending.unlink(missing_ok=True)

    def windows(self):
        return [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in read(self.pending, [])]


def admit_gold(root):
    """Reserve one historical request, including retries, across processes in this workspace."""
    folder = checked(root, ".state", "metals_daily")
    with lock_directory(folder):
        path = checked(folder, "requests.json")
        now = time.time()
        recent = [t for t in read(path, []) if now - t < 3600]
        if len(recent) >= 10:
            raise ProviderError("gold_hourly_limit")
        atomic(path, [*recent, now])
