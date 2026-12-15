# Embedding in ReMe

[中文](../zh/reme.md)

[Protocol](data.md) · [Storage layout](layout.md) · [Source behavior](sources.md)

This is a downstream integration design. The Finance MCP distribution provides the portable contracts. ReMe-specific adapters and QwenPaw changes remain in their own repositories.

## 1. Replace three independent ports

| Port | Standalone Finance MCP | ReMe host |
| --- | --- | --- |
| `StorageOp` | Verified local copies under the connector directory | Authorized storage operation bound to the host's FileSystem |
| `RunStore` | File journal and rebuildable index | Private checkpoint, run and delivery records |
| `EventHook` | Persistent local inbox | An idempotent context-agent queue |

A host may replace one or all ports. It can defer event delivery to its own process. Avoid scheduling the same connector from both services.

```python
async def collect_in_reme(connector, request, fs, scope, private_state, context_queue, log):
    ports = Ports(
        storage_op=ReMeStorageOp(fs, scope=scope, instance=request.connector),
        run_store=ReMeRunStore(private_state, instance=request.connector),
        event_hook=ContextAgentHook(context_queue),
        logger=log,
    )
    return await connector.collect(request, ports=ports)
```

Import `Ports` from `finance_mcp.data`. The adapter classes in this example are implemented by the host. Only the outer application chooses credentials and logging.

## 2. Changes from the provisional design

Stable source identity, source revision and local storage version serve different purposes. A run records the requested window, committed coverage and gaps independently of process status. A page commit couples version references with its checkpoint. Event delivery and consumption each have a receipt. A storage failure must leave the corresponding page uncommitted.

Use the published Python models and JSON examples in both projects. Reject unsupported event schema versions before acknowledgement. Preserve unknown deliveries for diagnosis. A remote host consumes the service's HTTP or MCP API. An embedded host can supply its own adapters without launching a second daemon.

## 3. ReMe ownership and access

Construct the storage adapter with the current scope and connector instance. Intersect file grants before accepting input or writing a body. Use host path parsing, storage primitives, expected-version checks and atomic writes. Keep source credentials, page tokens, receipts and indexes private. Persist documents under the authorized resource area. Keep generated memories and conclusions separate from downloaded copies.

The host owns scheduling and cancellation. Run bounded batches with its authorized storage and hook. Implement `RunStore.run(request)` as an async context manager that serializes a run and yields its saved result if present. Resume from committed coverage after a restart.

## 4. Route to Context Agent

```python
class ContextAgentHook:
    def __init__(self, queue):
        self.queue = queue

    async def deliver(self, event):
        return await self.queue.put_once(key=event.event_id, payload=event)
```

Return a receipt only after durable insertion or confirmation of the existing event. Use the same key on retry. The hook need not wait for model inference. Route through configured host capabilities and keep external addresses out of incoming event payloads. A custom hook replaces the local inbox for that run. If multiple consumers are required, track their acknowledgements independently.

## 5. Session watchers

ReMe can implement `BaseHarnessAgentWatcher(BaseDataConnector)` with source-specific session discovery and turn reading. Track progress per session. Ignore unfinished turns and truncated trailing lines until they are complete. Filter sensitive fields before producing a resource. Derive the ID from the harness, session and turn. Hash only stable turn content.

For example, if session A finished turn 7 and session B is generating turn 3, commit A7. If the process stops after writing B3 but before committing it, reuse the body and commit the page on recovery. Keep source discovery and permissions in ReMe.

## 6. Host logging and future work

| Location | Downstream change |
| --- | --- |
| ReMe application, context and logging utilities | Accept the outer logger and skip global initialization when embedded |
| QwenPaw memory manager | Supply the QwenPaw logger and verify with the installed ReMe version |
| ReMe connector components | Bind the source, storage, state, hook and file scope |
| ReMe harness adapters | Discover authorized sessions, filter and page turns |
| ReMe connector steps and presets | Own schedules, cleanup and delivery retries |
| ReMe context-layer guides | Reference the shared contracts and document host-specific grants |

Verify standalone Finance MCP, embedded ReMe and ReMe hosted by QwenPaw. Each log message should reach the intended host once. Closing the inner application must leave the outer logger usable. For separate processes correlate requests with IDs.
