"""Atomic file replacement and local directory locks for independent workers."""

import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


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
