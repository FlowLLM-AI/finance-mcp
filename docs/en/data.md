# Custom connectors

[中文](../zh/data.md)

Use `finance_mcp.components.connector` for a new source that needs durable progress or per-record revisions. The following types describe that optional protocol. See the [job reference](tools.md) for the actual responses of CLS and Binance.

A step calls the connector. Set `enable_serve: true` on jobs you intend to publish. Restart with `finance-mcp start` and inspect the schema from another terminal with `finance-mcp help name=JOB`. Check the same request through the [four interfaces](api.md) and verify that roles can access only permitted targets.

## Choose a progress model

| Source | Implementation | Progress |
| --- | --- | --- |
| Cursor or offset | Implement `BaseConnector.fetch(request)`. Return a `Page` or `None` when nothing changed | `next_cursor` and `has_more`. See the [page model](../../finance_mcp/components/connector/models.py) |
| Time range | Implement `stream` and `fetch_window` on a [WindowStep](../../finance_mcp/steps/connector/base.py) and bind a [TimeWindowConnector](../../finance_mcp/components/connector/time_window.py) | Return `WindowPage` with verified `complete_through`, `gaps` and any continuation token |

Keep each workspace, connector instance, dataset and mode separate. Use a distinct stream when filters change. Incremental and backfill checkpoints are independent. A backfill skips verified intervals unless `rescan` is set.

When a page limit interrupts a time window, return `has_more=true` and a new `next_token` from the provider adapter. The next scheduled run resumes that same window before moving on. A backfill drops the token once the window no longer overlaps missing history.

## Identify a revision

A `ResourceKey` combines the connector instance, stable source ID and source revision. When the source lacks a revision, hash stable content, excluding fetch times and temporary URLs. This offline check compares keys in memory.

```python
from finance_mcp.components.connector import ResourceKey, content_revision, unseen

first = ResourceKey("sample_feed", "42", content_revision("draft"))
edited = ResourceKey("sample_feed", "42", content_revision("final"))
assert list(unseen([first, edited, edited], known={first})) == [edited]
```

## Save a page and recover

1. Pass the current caller’s scope to [collect](../../finance_mcp/components/connector/base.py). The [storage and journal interfaces](../../finance_mcp/components/connector/ports.py) separate content from progress.
2. `StorageOp` saves each resource. `RunStore` commits the page references and next checkpoint together, checking the previous generation. A page marked `has_more` must advance its cursor.
3. The [local journal](../../finance_mcp/components/connector/journal.py) can reconstruct an interrupted run from committed pages. Replaying the same run returns its saved result. Start a new run to make more progress.
4. The [delivery helper](../../finance_mcp/components/connector/delivery.py) stores a terminal event before calling an optional `EventHook`. Use `event_id` to deduplicate delivery. A host that needs retries must process pending events.

## Read a completion event

In this synthetic time-window example the first day was committed and the second timed out. Check `has_more` as well as `covered` and `gaps`. A cursor-only feed has no time ranges.

```json
{
  "schema_version": 1,
  "event_id": "collection.finished/0123456789abcdef0123456789abcdef",
  "type": "collection.finished",
  "metadata": {
    "run_id": "0123456789abcdef0123456789abcdef",
    "connector": "sample_feed",
    "mode": "backfill",
    "phase": "manual",
    "status": "partial",
    "started_at": "2026-12-14T08:00:00Z",
    "finished_at": "2026-12-14T08:01:12Z",
    "requested": ["2026-12-12T00:00:00Z", "2026-12-14T00:00:00Z"],
    "covered": [["2026-12-12T00:00:00Z", "2026-12-13T00:00:00Z"]],
    "gaps": [["2026-12-13T00:00:00Z", "2026-12-14T00:00:00Z"]],
    "has_more": false,
    "pages": 1,
    "created": 2,
    "reused": 1,
    "manifest": "runs/0123456789abcdef0123456789abcdef/pages",
    "error": {"code": "TimeoutError", "retryable": true}
  }
}
```

Cleanup is off by default. Configure `retention_days` on the connector and inspect the dry run first. [Cleanup](../../finance_mcp/components/connector/cleanup.py) checks that a copy is replayable, unchanged and eligible for removal.

[Time window types](../../finance_mcp/components/connector/windows.py) · [Architecture](architecture.md) · [Documentation](index.md)
