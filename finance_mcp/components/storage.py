"""A version is addressable only through a validated key and its committed metadata."""

import asyncio
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from ..data import SavedResource, content_revision
from ..data.models import segment


def child(root, *names):
    path = Path(root)
    for part in names:
        path = path / segment(part)
        if path.is_symlink():
            raise ValueError("symlink in storage")
    return path


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        tmp = Path(output.name)
        try:
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


@contextmanager
def exclusive(root):
    import fcntl

    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with child(root, "write.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def read(path, default=None):
    if path.is_symlink():
        raise ValueError("invalid path")
    if not path.exists():
        return default
    return json.loads(path.read_bytes())


class LocalStorageOp:
    def __init__(self, workspace, instance):
        self.instance = instance
        self.root = child(workspace, "resource", instance, "items")
        self.state = child(workspace, "state", instance)

    def directory(self, key):
        if key.connector != self.instance:
            raise ValueError("foreign connector")
        return child(self.root, key.digest())

    def metadata(self, key):
        doc = read(child(self.directory(key), "meta.json"))
        if not doc:
            return None
        saved = SavedResource.model_validate(doc)
        if saved.key != key:
            raise ValueError("key mismatch")
        return saved

    def body(self, saved):
        if saved.suffix not in {".json", ".txt", ".md", ".csv", ".bin"}:
            raise ValueError("invalid suffix")
        return child(self.directory(saved.key), "content" + saved.suffix)

    async def lookup(self, key):
        return self.metadata(key)

    async def put_if_absent(self, item):
        return await asyncio.to_thread(self._put, item)

    def _put(self, item):
        data = item.body
        if isinstance(data, str):
            data = data.encode()
        if not isinstance(data, bytes):
            data = json.dumps(
                data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
            ).encode()
        sha = content_revision(data)
        key = item.key
        directory = self.directory(key)
        with exclusive(self.state):
            tombstone = read(child(self.state, "cleanup", key.digest() + ".json"))
            if tombstone:
                saved = SavedResource.model_validate(tombstone["saved"])
                if saved.key != key or saved.sha256 != sha:
                    raise ValueError("conflicting retired resource")
                return saved
            saved = self.metadata(key)
            if saved and saved.sha256 != sha:
                raise ValueError("conflicting revision")
            if saved and not self.body(saved).is_file():
                raise ValueError("missing content")
            if not saved:
                saved = SavedResource(
                    key=key,
                    uri=f"resource/{self.instance}/items/{key.digest()}/content{item.suffix}",
                    storage_version=uuid4().hex,
                    sha256=sha,
                    size=len(data),
                    suffix=item.suffix,
                    media_type=item.media_type,
                    published_at=item.published_at,
                    updated_at=item.updated_at,
                    replayable=item.replayable,
                )
            path = self.body(saved)
            if path.exists():
                if content_revision(path.read_bytes()) != sha:
                    raise ValueError("modified content")
            else:
                atomic(path, data)
            meta = child(directory, "meta.json")
            if not meta.exists():
                atomic(meta, saved.model_dump(mode="json"))
            return saved

    async def verify(self, saved):
        path = self.body(saved)
        return (
            self.metadata(saved.key) == saved
            and path.is_file()
            and content_revision(path.read_bytes()) == saved.sha256
        )

    async def delete_if_unchanged(self, saved):
        directory = self.directory(saved.key)
        path = self.body(saved)
        meta = child(directory, "meta.json")
        if not saved.replayable or not await self.verify(saved) or set(directory.iterdir()) != {path, meta}:
            return False
        path.unlink()
        meta.unlink()
        directory.rmdir()
        return True

    async def read(self, saved):
        if not await self.verify(saved):
            raise ValueError("modified or missing")
        raw = self.body(saved).read_bytes()
        if content_revision(raw) != saved.sha256:
            raise ValueError("modified")
        if saved.suffix == ".bin":
            return raw
        return json.loads(raw) if saved.suffix == ".json" else raw.decode()
