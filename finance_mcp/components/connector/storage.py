"""A version is addressable only through a validated key and its committed metadata."""

import asyncio
import fcntl
import json
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from flowllm import register

from ...utils.files import atomic, read
from .identity import content_revision
from .models import SavedResource, segment
from .ports import StorageOp


def child(root, *names):
    path = Path(root)
    for part in names:
        path = path / segment(part)
        if path.is_symlink():
            raise ValueError("symlink in storage")
    return path


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with child(root, "write.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


@register("local")
class LocalStorageOp(StorageOp):
    def open(self, connector, scope):
        workspace = self.app.paths.workspace if self.app else self.settings["workspace"]
        resource_dir = (
            self.app.config.resource_dir if self.app else self.settings.get("resource_dir", "resource")
        )
        return LocalResources(workspace, connector, resource_dir)


class LocalResources:
    def __init__(self, workspace, instance, resource_dir="resource"):
        self.instance = instance
        base = Path(workspace).resolve()
        resources = base / resource_dir
        if (
            resources.resolve() != resources
            or base not in resources.parents
            or Path(resource_dir).is_absolute()
        ):
            raise ValueError("unsafe resource directory")
        self.root = child(resources, instance, "items")
        self.prefix = self.root.relative_to(base).as_posix()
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
        elif not isinstance(data, bytes):
            data = json.dumps(
                data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
            ).encode()
        sha = content_revision(data)
        key = item.key
        directory = self.directory(key)
        with exclusive(self.state):
            tombstone = read(child(self.state, "cleanup", directory.name + ".json"))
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
                    uri=f"{self.prefix}/{directory.name}/content{item.suffix}",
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

    def _verified_bytes(self, saved) -> bytes | None:
        path = self.body(saved)
        if self.metadata(saved.key) != saved or not path.is_file():
            return None
        data = path.read_bytes()
        return data if content_revision(data) == saved.sha256 else None

    async def verify(self, saved):
        return self._verified_bytes(saved) is not None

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
        raw = self._verified_bytes(saved)
        if raw is None:
            raise ValueError("modified or missing")
        if saved.suffix == ".bin":
            return raw
        return json.loads(raw) if saved.suffix == ".json" else raw.decode()
