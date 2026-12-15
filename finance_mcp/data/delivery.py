import asyncio

from .models import RunEvent


async def deliver(ports, event):
    if ports.event_hook is None:
        return False
    try:
        receipt = await asyncio.wait_for(ports.event_hook.deliver(event), 10)
        await ports.run_store.acknowledge(event.event_id, receipt)
        return True
    except Exception as exc:
        failed = getattr(ports.run_store, "delivery_failed", None)
        if failed:
            await failed(event.event_id, type(exc).__name__)
        if ports.logger:
            ports.logger.warning("delivery pending event=%s", event.event_id)
        return False


async def finish(ports, metadata):
    event = RunEvent(event_id="collection.finished/" + metadata.run_id, metadata=metadata)
    await ports.run_store.finish(metadata, event)
    await deliver(ports, event)
    return metadata
