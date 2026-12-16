import logging
from datetime import timedelta

from .models import CleanupResult, SavedResource, utcnow


def schedule(state, trigger, every, interval):
    """One check per trigger even when a job combines several collection steps."""
    if state.get("trigger") == trigger:
        return False
    state["trigger"] = trigger
    count = state.get("runs_since_cleanup", 0) + 1
    now = utcnow().timestamp()
    last = state.get("last_cleanup_at")
    due = count >= every if every else last is None or now - last >= interval
    state["runs_since_cleanup"] = 0 if due else count
    if due:
        state["last_cleanup_at"] = now
    return due


def dates(paths, cutoff, state):
    """Visit eligible daily lists once, starting where the last batch stopped."""
    after = state.get("day", "")
    today = cutoff.date().isoformat()
    eligible = (p for p in paths if p.name.endswith(".jsonl") and p.name[:10] <= today)
    return sorted(eligible, key=lambda path: (path.name < after, path.name))


def read_day(data, name, state, cutoff, limit):
    lines = data.splitlines()
    start = state.get("offset", 0) if state.get("day") == name else 0
    if start >= len(lines):
        start = 0
    end = min(start + limit, len(lines))
    state.update(day=name if end < len(lines) else name + "~", offset=end if end < len(lines) else 0)
    refs = (SavedResource.model_validate_json(line) for line in lines[start:end])
    return [ref for ref in refs if ref.saved_at <= cutoff], end - start


async def clean(request, store, storage):
    result = CleanupResult()
    if not request.retention_days:
        return result
    cutoff = utcnow() - timedelta(days=request.retention_days)
    for saved in await store.expired(cutoff, request.limit):
        key = saved.key.digest()
        try:
            if not saved.replayable or not await store.deletable(key) or not await storage.verify(saved):
                result.skipped.append(key)
                continue
            result.candidates.append(key)
            if not request.dry_run:
                if await store.remove(saved, storage):
                    result.deleted.append(key)
                else:
                    result.skipped.append(key)
        except Exception:
            logging.getLogger(__name__).exception("failed to clean %s", key)
            result.failed.append(key)
    return result
