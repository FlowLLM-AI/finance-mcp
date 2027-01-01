"""Recover and download batches against the same daily roster revision."""

import asyncio
from hashlib import sha256

from finance_mcp.core.files import atomic, commit

from ..quality.intraday import daily_units
from ..quality.minutes import MINUTE_COLUMNS, grid, minute_gaps, minute_requirements
from .frames import concat_frames


def read_batch(path, day, freq, batch, volumes=None, exception=None, schema=None):
    import pandas as pd

    if not path.is_file() or path.is_symlink():
        return None
    # Checkpoints are expendable. An unreadable one must not block every future retry.
    try:
        frame = pd.read_parquet(path)
        if schema is not None and frame.dtypes.to_dict() != schema:
            return None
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


def _combine(parts, missing_only):
    frame = concat_frames(parts)
    if missing_only:
        # Concatenation can silently promote columns or create null fields on
        # the original rows. A roster addition must preserve their exact schema.
        prior = parts[0]
        if not frame.iloc[: len(prior)].equals(prior):
            raise ValueError("Fund additions changed previously published rows or types")
    return frame


def _fund_volumes(store, day, codes, volumes, references):
    """Check every new ETF against the same daily lots and dated exceptions."""
    daily = store.snapshot(["fund_daily"], day, day)
    if daily.partitions["fund_daily"][day] != references["fund_daily", day]:
        raise ValueError(f"Changed fund_daily reference on {day}")
    quotes = daily.table("fund_daily", day)
    if not {"ts_code", "trade_date", "vol"}.issubset(quotes.columns):
        raise ValueError(f"Incomplete fund_daily volume reference on {day}")
    strict = {c: volumes[c] for c in codes if c in volumes}
    return volumes | daily_units(quotes, day, set(codes), strict)


def _retain_history(store, target, day, freq, expected, volumes, details, references):
    """An expansion may add whole symbols only. Do not revise previously published bars."""
    import pandas as pd

    info = store.info(target, day)
    if not info:
        raise FileNotFoundError(f"Missing prior partition {target}/{day}")
    with store.pinned_path(target, day, info["revision"]) as path:
        frame = pd.read_parquet(path)
    if info.get("status") or len(frame) != info["rows"] or not MINUTE_COLUMNS.issubset(frame):
        raise ValueError(f"Invalid prior partition {target}/{day}")
    codes = set(frame.ts_code)
    if codes.difference(expected) or minute_gaps(
        frame, day, freq, codes, volumes, details.get("volume_exceptions")
    ):
        raise ValueError(f"Cannot extend inconsistent {target}/{day}")
    missing = sorted(set(expected) - codes)
    if missing:
        details["repair"] = {
            "previous_revision": info["revision"],
            "codes": missing,
            "fund_daily": references["fund_daily", day],
            "etf_basic": references["etf_basic", "static"],
        }
    return frame, missing


async def download(
    client, store, spec, day, freq, target, details, *, guard, missing_only=False, create_only=False
):
    references = {}
    pending, dependency, volumes = await asyncio.to_thread(
        minute_requirements, store, spec.market, day, freq, details, references=references
    )
    exception = details.get("volume_exceptions")
    points = grid(day, freq)
    size = 6000 // len(points)
    checkpoint = store.state(target, day) / "partial"
    parts = []
    schema = None
    unresolved = []
    causes = {}
    expected = len(pending)
    if missing_only:
        prior, pending = await asyncio.to_thread(
            _retain_history, store, target, day, freq, pending, volumes, details, references
        )
        if not pending:
            return None, None, references
        parts.append(prior)
        schema = prior.dtypes.to_dict()
    if missing_only or create_only:
        if spec.market != "a_etf":
            raise ValueError("Fund repair requires ETF minutes")
        volumes = await asyncio.to_thread(_fund_volumes, store, day, pending, volumes, references)
    for i in range(0, len(pending), size):
        batch = pending[i : i + size]
        symbols = ",".join(batch)
        fingerprint = sha256((symbols + dependency).encode()).hexdigest()
        path = checkpoint / (fingerprint + ".parquet")
        frame = await asyncio.to_thread(read_batch, path, day, freq, batch, volumes, exception, schema)
        if frame is not None:
            parts.append(frame)
            continue
        missing = batch
        frames = []
        part = None
        for _ in range(2):
            args = {
                "ts_code": ",".join(missing),
                "freq": freq,
                "start_date": min(points),
                "end_date": max(points),
            }
            part = await client.query(
                spec.endpoint,
                args,
                spec.request_fields,
                guard=guard,
            )
            if part.empty:
                continue
            complete, missing = await asyncio.to_thread(
                complete_rows, part, day, freq, missing, volumes, exception
            )
            if not complete.empty:
                frames.append(complete)
            if not missing:
                break
        if missing and part is not None:
            unresolved.extend(missing)
            present = set(part.ts_code) if not part.empty else set()
            invalid = set(minute_gaps(part.assign(freq=freq), day, freq, missing)) if present else set()
            for code in missing:
                if code not in present:
                    causes[code] = "empty"
                elif code in invalid:
                    causes[code] = "invalid grid or price"
                else:
                    causes[code] = "volume mismatch or failed checkpoint"
            if not missing_only:
                break
            # A partial batch is never a reusable full-batch checkpoint.
            parts.extend(frames)
        else:
            parts.append(await commit(save_batch, path, frames))
    if unresolved:
        if not missing_only or len(unresolved) == len(pending):
            raise ValueError(
                f"Incomplete {freq} for {len(unresolved)} securities: {dict(list(causes.items())[:5])}"
            )
        details.update(expected=expected, missing=sorted(unresolved), missing_reasons=causes)
        details["repair"]["codes"] = sorted(set(pending) - set(unresolved))
    if not parts:
        raise ValueError("Missing minute quotes")
    return await asyncio.to_thread(_combine, parts, missing_only), checkpoint, references
