"""Recover and download batches against the same daily roster revision."""

import asyncio
from hashlib import sha256

from ....utils.files import atomic, commit
from ....utils.frames import concat_frames
from ..quality.minutes import MINUTE_COLUMNS, grid, minute_gaps, minute_requirements


def read_batch(path, day, freq, batch, volumes=None, exception=None):
    import pandas as pd

    if not path.is_file() or path.is_symlink():
        return None
    # Checkpoints are expendable. An unreadable one must not block every future retry.
    try:
        frame = pd.read_parquet(path)
        if not MINUTE_COLUMNS.issubset(frame.columns) or set(frame.ts_code) != set(batch):
            return None
        return None if minute_gaps(frame, day, freq, batch, volumes, exception) else frame
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def complete_rows(part, day, freq, missing, volumes=None, exception=None):
    part = part[part.ts_code.isin(missing)].assign(freq=freq)
    missing = minute_gaps(part, day, freq, missing, volumes, exception)
    return part[~part.ts_code.isin(missing)], missing


def save_batch(path, frames):
    import pandas as pd

    frame = pd.concat(frames, ignore_index=True)
    atomic(path, frame.to_parquet(index=False))
    return frame


async def download(client, spec, day, freq, target, details, *, guard):
    store = client.store
    references = {}
    pending, dependency, volumes = await asyncio.to_thread(
        minute_requirements, store, spec.market, day, freq, details, references=references
    )
    exception = details.get("volume_exception")
    points = grid(day, freq)
    size = 6000 // len(points)
    checkpoint = store.state(target, day) / "partial"
    parts = []
    for i in range(0, len(pending), size):
        batch = pending[i : i + size]
        symbols = ",".join(batch)
        fingerprint = sha256((symbols + dependency).encode()).hexdigest()
        path = checkpoint / (fingerprint + ".parquet")
        frame = await asyncio.to_thread(read_batch, path, day, freq, batch, volumes, exception)
        if frame is not None:
            parts.append(frame)
            continue
        missing = batch
        frames = []
        for _ in range(2):
            args = {
                "ts_code": ",".join(missing),
                "freq": freq,
                "start_date": min(points),
                "end_date": max(points),
            }
            part = await client.query(
                spec.endpoint or spec.name,
                args,
                spec.request_fields,
                guard=guard,
            )
            if part.empty:
                continue
            complete, missing = await asyncio.to_thread(
                complete_rows, part, day, freq, missing, volumes, exception
            )
            frames.append(complete)
            if not missing:
                break
        if missing:
            raise ValueError(
                f"Incomplete {freq} grid or volume mismatch for {len(missing)} securities: {missing[:5]}"
            )
        frame = await commit(save_batch, path, frames)
        parts.append(frame)
    if not parts:
        raise ValueError("Missing minute quotes")
    return await asyncio.to_thread(concat_frames, parts), checkpoint, references
