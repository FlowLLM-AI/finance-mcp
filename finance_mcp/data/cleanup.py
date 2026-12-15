from datetime import timedelta

from .models import CleanupResult, utcnow


async def clean(request, ports):
    result = CleanupResult()
    if not request.retention_days:
        return result
    cutoff = utcnow() - timedelta(days=request.retention_days)
    store = ports.run_store
    for saved in await store.expired(cutoff, request.limit):
        key = saved.key.digest()
        try:
            if (
                not saved.replayable
                or not await store.deletable(key)
                or not await ports.storage_op.verify(saved)
            ):
                result.skipped.append(key)
                continue
            result.candidates.append(key)
            if not request.dry_run:
                if await store.remove(saved, ports.storage_op):
                    result.deleted.append(key)
                else:
                    result.skipped.append(key)
        except Exception:
            result.failed.append(key)
    return result
