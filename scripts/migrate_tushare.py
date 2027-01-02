"""One-time offline converter. Run from a checkout, never from a collector."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pyarrow.parquet as pq


def signature(path):
    st = path.stat()
    return [st.st_ino, st.st_size, st.st_mtime_ns]


def files(root, *, output=False):
    """Inventory complete partition directories without a separate network stat for every entry."""

    def walk(folder):
        with os.scandir(folder) as entries:
            for entry in entries:
                if not output and folder == root and entry.name.startswith("."):
                    continue
                if entry.is_symlink():
                    raise ValueError(f"Linked entry: {entry.path}")
                if entry.is_dir(follow_symlinks=False):
                    yield from walk(Path(entry.path))
                elif entry.is_file(follow_symlinks=False) and (output or entry.name.endswith(".parquet")):
                    yield Path(entry.path)
                else:
                    raise ValueError(f"Unexpected entry: {entry.path}")

    yield from walk(root)


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy_version(source, index, cache):
    """Check the copy, including the Parquet footer, without touching the original."""
    if index.resolve() != index or source.is_symlink():
        raise ValueError(f"Unsafe partition: {source}")
    stat = signature(source)
    saved = cache.get(str(source))
    if saved and saved["src"] == stat:
        out = index.with_suffix("." + saved["revision"] + ".parquet")
        if not out.is_symlink() and out.exists() and signature(out) == saved["dst"]:
            return saved
    index.parent.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=index.parent, delete=False) as dest:
        temp = Path(dest.name)
        try:
            with source.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    hasher.update(chunk)
                    dest.write(chunk)
            dest.flush()
            os.fsync(dest.fileno())
            dest.close()
            revision = hasher.hexdigest()
            out = index.with_suffix("." + revision + ".parquet")
            if source.is_symlink() or out.is_symlink() or signature(source) != stat:
                raise ValueError(f"Unsafe or changing partition: {source}")
            if not out.exists():
                os.replace(temp, out)
            if checksum(out) != revision:
                raise ValueError(f"Invalid copy: {out}")
            rows = pq.read_metadata(out).num_rows
            return {
                "path": str(source),
                "revision": revision,
                "rows": rows,
                "src": stat,
                "dst": signature(out),
            }
        finally:
            temp.unlink(missing_ok=True)


def entries(path):
    if path.exists():
        with path.open() as stream:
            for line in stream:
                yield json.loads(line)


def bulk(args):
    cache = {r["path"]: r for r in entries(args.receipts)}

    def handle(path):
        stem = BACKUP.sub("", path.stem)
        index = args.target / path.relative_to(args.source).parent / (stem + ".json")
        try:
            return copy_version(path, index, cache)
        except Exception as exc:
            return {"error": str(exc), "path": str(path)}

    consume(args, files(args.source), handle)


def consume(args, tasks, handle):
    from itertools import islice

    tasks = iter(tasks)
    stats = Counter()
    with args.receipts.open("a") as stream, ThreadPoolExecutor(args.workers) as pool:
        while batch := list(islice(tasks, 1024)):
            for rec in pool.map(handle, batch):
                if "error" in rec:
                    print("ERROR", rec, flush=True)
                    stats["errors"] += 1
                    continue
                for item in rec.get("copies", [rec]):
                    stream.write(json.dumps(item, separators=(",", ":")) + "\n")
                    stats["copies"] += 1
                    stats["bytes"] += item["src"][1]
                stats.update(rec.get("counts", {}))
                stats["processed"] += 1
            stream.flush()
            print(dict(stats), flush=True)
    if stats["errors"] or not stats["processed"]:
        raise RuntimeError(f"Incomplete run: {stats}")
    print("DONE", dict(stats), flush=True)


BACKUP = re.compile(r"\.before-\d+-([0-9a-f]{8})$")
SYSTEM = {"dataset", "day", "started", "observed_at", "finished", "changed"}


def partition(path):
    """Decode a legacy path relative to the source. Preserve ticker punctuation."""
    name = BACKUP.sub("", path.stem)
    parts = path.parts
    if len(parts) == 2:
        return name, "static"
    if len(parts) == 3:
        return parts[1], name
    if len(parts) == 4 and parts[1] == parts[2][:4]:
        return name, parts[2]
    if len(parts) == 5 and parts[1] == "realtime":
        return parts[3] + "_" + name, parts[2]
    raise ValueError(f"Unknown partition path: {path}")


def identity(event):
    return event["dataset"], str(event["day"])


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("Missing publication time zone")
    return dt


def timeline(info, events, available):
    """Use evidence of publication only. A file date never implies market availability."""
    history = []
    latest = info["revision"]
    if latest not in available or info["rows"] != available[latest]:
        raise ValueError("Incorrect current data or row count")
    evidence = {}
    for event in events:
        if identity(event) != identity(info):
            raise ValueError("Observation belongs to a different partition")
        stamp = event["observed_at"]
        if "finished" in event or (stamp, event["revision"]) not in evidence:
            evidence[stamp, event["revision"]] = event
    current = info["observed_at"], latest
    evidence.setdefault(current, info)
    ordered = sorted(evidence.values(), key=lambda e: instant(e["observed_at"]))
    if (ordered[-1]["observed_at"], ordered[-1]["revision"]) != current:
        raise ValueError("Publication state behind observations")
    for event in ordered:
        revision = event["revision"]
        observed = event["observed_at"]
        stamp = event.get("finished", observed)
        if instant(stamp) < instant(observed):
            raise ValueError("Observation finished before publication")
        if history and instant(stamp) < instant(history[-1]["published_at"]):
            stamp = history[-1]["published_at"]
        if revision in available and available[revision] != event["rows"]:
            raise ValueError("Incorrect historical row count")
        if history and all(history[-1].get(k) == event.get(k) for k in ("revision", "repair", "status")):
            continue
        entry = {k: v for k, v in event.items() if k not in SYSTEM}
        entry.update(published_at=stamp, time_source="finished" if "finished" in event else "observed_at")
        if revision not in available:
            entry["unavailable"] = True
        history.append(entry)
    doc = {"started": info["started"], "observed_at": info["observed_at"], "history": history}
    details = {k: v for k, v in info.items() if k not in SYSTEM | {"revision", "rows"}}
    if details != {
        k: v for k, v in history[-1].items() if k not in {"revision", "rows", "published_at", "time_source"}
    }:
        doc["observation"] = details
    unknown = set(available).difference(event["revision"] for event in history)
    if unknown:
        doc["unverified"] = [{"revision": rev, "rows": available[rev]} for rev in sorted(unknown)]
    return doc


def save(path, data, verify):
    if path.is_symlink():
        raise ValueError(f"Linked output: {path}")
    if path.exists() and path.read_bytes() == data:
        return
    if verify:
        raise ValueError(f"Verification failed: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def auxiliary(args, path):
    if path.is_symlink():
        raise ValueError(f"Linked input: {path}")
    if path.is_dir():
        for child in path.iterdir():
            auxiliary(args, child)
        return
    dest = args.target / path.relative_to(args.source)
    if dest.resolve() != dest:
        raise ValueError(f"Linked output: {dest}")
    if path.is_file():
        save(dest, path.read_bytes(), args.action == "verify")
        args.auxiliary.add(dest)
    else:
        raise ValueError(f"Unknown entry: {path}")


def states(args):
    for dataset in (args.source / ".state").iterdir():
        if dataset.is_symlink() or not dataset.is_dir():
            raise ValueError(f"Unknown state: {dataset}")
        with os.scandir(dataset) as entries:
            for entry in entries:
                if entry.is_symlink():
                    raise ValueError(f"Linked state: {entry.path}")
                if entry.is_dir(follow_symlinks=False):
                    yield dataset.name, entry.name
                else:
                    auxiliary(args, Path(entry.path))


def prior_copies(folders):
    """An explicit repair backup may prove an earlier publication that has since rotated out."""
    by_key = defaultdict(list)
    for folder in folders:
        for path in folder.glob("*/*/info.json"):
            if path.resolve() != path:
                raise ValueError(f"Linked repair metadata: {path}")
            event = json.loads(path.read_bytes())
            key = identity(event)
            if key != (path.parent.parent.name, path.parent.name):
                raise ValueError(f"Unexpected repair partition: {path}")
            original = path.with_name("original.parquet")
            if original.is_symlink():
                raise ValueError(f"Linked backup: {original}")
            by_key[key].append((event, original if original.is_file() else None))
    return by_key


def build(args):
    verify = args.action == "verify"
    args.auxiliary = set()
    cache = {}
    captured = defaultdict(list)
    for receipt in entries(args.receipts):
        cache[receipt["path"]] = receipt
        path = Path(receipt["path"])
        if path.is_relative_to(args.source):
            rel = path.relative_to(args.source)
            k = tuple(rel.parts[1:3]) if rel.parts[0] == ".state" else partition(rel)
            captured[k].append(receipt)
    paths = defaultdict(list)
    observations = defaultdict(list)
    for path in files(args.source):
        paths[partition(path.relative_to(args.source))].append(path)
    for log in sorted((args.source / ".observations").glob("*.jsonl")):
        for event in entries(log):
            if event.get("revision"):
                observations[identity(event)].append(event)
    for folder in args.source.iterdir():
        if folder.name.startswith(".") and folder.name != ".state":
            auxiliary(args, folder)
    extras = prior_copies(args.backup)
    missing = set(extras).difference(paths)
    if missing:
        raise ValueError(f"Unknown backup partition: {sorted(missing)[:5]}")
    keys = set(states(args))
    missing = set(paths).difference(keys)
    if missing:
        raise ValueError(f"Missing state for {len(missing)} partitions: {sorted(missing)[:5]}")
    print("INVENTORY", len(paths), len(keys), len(observations), flush=True)

    expected = set()

    def convert(key):
        state = args.source.joinpath(".state", *key)
        children = {p.name: p for p in state.iterdir()}
        for name, path in children.items():
            if path.is_symlink() or name in {"publishing.json", "previous.parquet"}:
                raise ValueError(f"Unsafe or incomplete transaction: {path}")
            if name not in {"active", "info.json", "retained.parquet", "repairs"}:
                auxiliary(args, path)
        if key not in paths:
            if children.keys() & {"info.json", "retained.parquet", "repairs"}:
                raise ValueError("Missing publication data")
            return {"copies": [], "counts": {"idle": 1}}
        items = paths[key]
        (latest,) = [p for p in items if not BACKUP.search(p.stem)]
        index = args.target / latest.relative_to(args.source).with_suffix(".json")
        if index.resolve() != index:
            raise ValueError(f"Linked output: {index}")
        info = json.loads(children["info.json"].read_bytes())
        if identity(info) != key:
            raise ValueError(f"Wrong state: {identity(info)}")
        events = list(observations.get(key, []))
        archives = []
        if "retained.parquet" in children:
            archives.append(children["retained.parquet"])
        if "repairs" in children:
            for repair in children["repairs"].iterdir():
                if repair.is_symlink():
                    raise ValueError("Linked repair")
                if repair.is_dir():
                    for record in repair.iterdir():
                        if record.is_symlink() or record.suffix != ".json":
                            raise ValueError(f"Unknown repair record: {record}")
                        event = json.loads(record.read_bytes())
                        if event["revision"] != repair.name:
                            raise ValueError("Mismatched repair record")
                        events.append(event)
                elif repair.suffix == ".parquet":
                    archives.append(repair)
                else:
                    raise ValueError(f"Unknown repair: {repair}")
        originals = {}
        for event, original in extras.get(key, []):
            events.append(event)
            if original:
                originals[original] = event["revision"]
        available = {}
        copies = []
        for path in items + archives + list(originals):
            if verify:
                rec = cache[str(path)]
                out = index.with_suffix("." + rec["revision"] + ".parquet")
                if (
                    out.is_symlink()
                    or signature(path) != rec["src"]
                    or signature(out) != rec["dst"]
                    or (rec["revision"] not in available and checksum(out) != rec["revision"])
                ):
                    raise ValueError(f"Unverified or changed data: {path}")
            else:
                rec = copy_version(path, index, cache)
                if rec is not cache.get(str(path)):
                    copies.append(rec)
            rev = rec["revision"]
            if path in originals and rev != originals[path]:
                raise ValueError(f"Wrong repair backup digest: {path}")
            if path == latest and rev != info["revision"]:
                raise ValueError("Latest revision mismatch")
            if path.parent.name == "repairs" and rev != path.stem:
                raise ValueError("Corrupt repair")
            if (match := BACKUP.search(path.stem)) and not rev.startswith(match[1]):
                raise ValueError("Corrupt backup")
            available[rev] = rec["rows"]
        # A live writer may rotate an old version out between pre-copy and the final freeze.
        recovered = 0
        for receipt in captured.get(key, []):
            rev = receipt["revision"]
            if rev in available:
                continue
            if not re.fullmatch(r"[0-9a-f]{64}", rev):
                raise ValueError("Invalid receipt digest")
            out = index.with_suffix("." + rev + ".parquet")
            if out.is_symlink() or signature(out) != receipt["dst"] or checksum(out) != rev:
                raise ValueError(f"Invalid staged backup: {out}")
            rows = pq.read_metadata(out).num_rows
            if rows != receipt["rows"]:
                raise ValueError(f"Invalid backup row count: {out}")
            available[rev] = rows
            recovered += 1
        if verify:
            expected.add(index)
            expected.update(index.with_suffix("." + rev + ".parquet") for rev in available)
        doc = timeline(info, events, available)
        save(index, json.dumps(doc, sort_keys=True, allow_nan=False).encode(), verify)
        return {
            "copies": copies,
            "counts": {
                "partitions": 1,
                "versions": len(available),
                "events": len(doc["history"]),
                "unavailable": sum(bool(h.get("unavailable")) for h in doc["history"]),
                "unverified": len(doc.get("unverified", [])),
                "retained": len(archives),
                "backup_records": len(extras.get(key, [])),
                "rotated": recovered,
            },
        }

    def handle(key):
        try:
            return convert(key)
        except Exception as exc:
            return {"error": repr(exc), "key": key}

    consume(args, sorted(keys), handle)
    if verify:
        mismatch = (expected | args.auxiliary).symmetric_difference(files(args.target, output=True))
        if mismatch:
            raise ValueError(f"Unaccounted outputs: {len(mismatch)} {sorted(mismatch)[:3]}")
        print(
            "VERIFIED",
            len(expected),
            "partition files and",
            len(args.auxiliary),
            "auxiliary files",
            flush=True,
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["copy", "index", "verify"])
    ap.add_argument("source", type=Path)
    ap.add_argument("target", type=Path)
    ap.add_argument("receipts", type=Path)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument(
        "--backup", type=Path, action="append", default=[], help="Verified pre-repair backup root"
    )
    args = ap.parse_args()
    os.umask(0o077)
    args.source = args.source.resolve(strict=True)
    if args.target.is_symlink() or args.receipts.is_symlink():
        ap.error("Refusing a linked target or receipt file")
    args.target = args.target.resolve()
    args.backup = [path.resolve(strict=True) for path in args.backup]
    args.receipts = args.receipts.resolve()
    if args.source.is_relative_to(args.target) or args.target.is_relative_to(args.source):
        ap.error("Expected separate source and staging roots")
    if args.receipts.is_relative_to(args.source) or args.receipts.is_relative_to(args.target):
        ap.error("Keep migration receipts outside both archives")
    if any((args.source / name).is_symlink() for name in (".state", ".observations")):
        ap.error("Refusing linked state or observations")
    if not (args.source / ".state").is_dir():
        ap.error("Missing source state")
    binding = args.receipts.with_name(args.receipts.name + ".roots")
    roots = [str(args.source), str(args.target)]
    if args.workers < 1:
        ap.error("Expected a positive worker count")
    if binding.exists():
        if binding.is_symlink() or json.loads(binding.read_bytes()) != roots:
            ap.error("Migration receipts belong to different directories")
    else:
        if (
            args.action != "copy"
            or args.receipts.exists()
            or (args.target.exists() and any(args.target.iterdir()))
        ):
            ap.error("Start with copy into an empty staging directory")
        with binding.open("x") as f:
            json.dump(roots, f)
    if args.action == "copy":
        bulk(args)
    else:
        build(args)


if __name__ == "__main__":
    main()
