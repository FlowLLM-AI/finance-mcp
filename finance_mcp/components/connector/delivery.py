"""Persist terminal events before contacting any external consumer."""

import asyncio

from .models import RunEvent


async def deliver(store, hook, event):
    if hook is None:
        return False
    try:
        receipt = await asyncio.wait_for(hook.deliver(event), 10)
        await store.acknowledge(event.event_id, receipt)
        return True
    except Exception as exc:
        await store.delivery_failed(event.event_id, type(exc).__name__)
        return False


async def finish(store, hook, metadata, event_model=RunEvent):
    event = event_model(event_id="collection.finished/" + metadata.run_id, metadata=metadata)
    await store.finish(metadata, event)
    await deliver(store, hook, event)
