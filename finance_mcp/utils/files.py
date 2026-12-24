"""Atomic file replacement and local directory locks for independent workers."""

import asyncio
import fcntl
import json
import os
import tempfile
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path


class StorageError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


async def commit(write, /, *args, **kwargs):
    """Keep the caller's claim until an in-flight disk mutation has finished."""
    task = asyncio.create_task(asyncio.to_thread(write, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError as cancelled:
        # Keep the lock through repeated cancellation. A write failure must not resume the batch.
        while not task.done():
            try:
                await asyncio.wait({task})
            except asyncio.CancelledError:
                continue
        raise cancelled from task.exception()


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
def lock_directory(root: Path):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def read(path, default=None):
    if path.is_symlink():
        raise ValueError("invalid path")
    if not path.exists():
        return default
    return json.loads(path.read_bytes())


def checked(root: Path, *parts) -> Path:
    path = root.joinpath(*parts)
    if path.resolve() != path or not path.is_relative_to(root):
        raise StorageError("invalid_path")
    return path


@asynccontextmanager
async def collecting(folder: Path):
    """Serialize upstream requests per target across workers, without blocking the event loop."""
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True, mode=0o700)
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.1)
        yield
    finally:
        os.close(fd)
