# Connector and storage contracts

[中文](../zh/data.md)

[Sources](sources.md) · [ReMe integration](reme.md) · [Models](../../finance_mcp/data/models.py)

A connector decides what a source returned. A storage operation decides where to store it. A run store commits progress. An event hook decides who receives the result. An immediate search bypasses the persistent collection lifecycle.

Suppose one page contains a known article, a new article and a third article that fails during storage. The first two bodies may already exist. The checkpoint must stay at the previous committed page. On retry, verify the saved bodies and commit the page. The second article still counts as newly committed even though its body survived the failed attempt.

## 1. Implement a source

Import the [base class](../../finance_mcp/data/base.py) and [ports](../../finance_mcp/data/ports.py) without loading the service. The host chooses the authorized storage, journal, hook and logger.

```python
from finance_mcp.data import Ports


async def collect(connector, request, storage, journal, hook, logger):
    ports = Ports(storage_op=storage, run_store=journal, event_hook=hook, logger=logger)
    return await connector.collect(request, ports=ports)
```

Implement `fetch` for the upstream source. The example assumes an injected client with stable bulletin IDs, revisions and verified time boundaries.

```python
from finance_mcp.data import BaseDataConnector, Page, Resource, ResourceKey


class BulletinConnector(BaseDataConnector):
    def __init__(self, instance, client):
        self.instance = instance
        self.client = client

    async def fetch(self, request):
        batch = await self.client.list_bulletins(
            window=request.window,
            after=request.anchor,
            token=request.page_token,
            limit=request.limit,
        )
        return Page(
            items=tuple(
                Resource(
                    key=ResourceKey(self.instance, row.id, row.revision),
                    media_type="text/plain",
                    suffix=".txt",
                    body=row.text,
                    replayable=False,
                )
                for row in batch.rows
            ),
            next_token=batch.next_token,
            has_more=batch.next_token is not None,
            complete_through=batch.complete_through,
            gaps=batch.gaps,
        )
```

The default planner splits uncovered backfill intervals into UTC day windows. Incremental requests may reread an overlap. Override `plan` for another partition scheme and `retention_for` for a source-specific policy. The shared collector handles page, byte and time limits, cancellation, cursor advancement and finalization.

The stand-alone service also needs source planning, read access and reconciliation. Custom backends for those jobs must implement the operations used by [JournalRunStore](../../finance_mcp/components/journal.py) and [LocalStorageOp](../../finance_mcp/components/storage.py). A host using only the portable protocol can supply its own adapters.

## 2. Identities and contracts

| Model | Fields and purpose |
| --- | --- |
| `CollectRequest` | Run ID, connector, mode, phase, fixed start and end, stream, rescan flag and budgets |
| `FetchRequest` | Current window, contiguous anchor, opaque page token and page size |
| `ResourceKey` | Connector instance, stable source ID and source revision |
| `Resource` | Key, body, suffix, media type, source times, optional provenance and replay policy |
| `Page` | Items, next token, continuation flag, verified boundary and gaps |
| `SavedResource` | Key, URI, local storage version, stored digest, byte size, time and replay policy |
| `PageCommit` | Run, stream, references, changed keys, covered intervals and the next checkpoint |
| `Checkpoint` | Generation, contiguous anchor, unfinished window, page token and merged coverage |
| `RunMetadata` | Requested interval, outcomes, counts, manifest reference, timestamps and sanitized error |
| `RunEvent` | Schema version, stable event ID, type and final metadata |
| `CleanupResult` | Candidate, deleted, skipped and failed identifiers |

`ResourceKey.digest()` hashes the compact UTF-8 JSON array `[connector, source_id, revision]` with SHA-256. Preserve non-ASCII text. Compute a synthetic revision from stable content when needed. Exclude retrieval time and temporary links. Local storage version and content digest protect the copy independently of the upstream revision.

Scope checkpoint streams by workspace, connector instance, dataset, filters and mode. Change the instance or namespace when account or filtering semantics change. Track backfill and incremental coverage separately. Keep provider credentials and cursor details private.

## 3. Commit and recover a page

```text
<workspace>/
├── daemon/                              # FlowLLM supervision
├── resource/<connector>/items/<key_digest>/
│   ├── content.json
│   └── meta.json
├── state/<connector>/
│   ├── pages/<seq>.json
│   ├── runs/<run_id>/start.json
│   ├── runs/<run_id>/run.lock
│   ├── runs/<run_id>/final.json
│   ├── receipts/<event_digest>.json
│   ├── unresolved/<run_id>.json
│   ├── outbox/<run_id>.json
│   ├── cleanup/<key_digest>.json
│   ├── write.lock
│   └── index.db
└── inbox/<event_digest>.json
```

The default workspace is `.finance-mcp`. Logs go under `<launch directory>/logs/finance-mcp-<workspace_id>/`. Each connector owns a separate resource directory. Use validated single path components, a complete key digest and a controlled suffix. Do not trust upstream filenames.

1. Authorize the request. Fix a plan and reserve the run by owner, connector and request key. A retry reuses its original time bounds. Different arguments on the same key conflict. `CollectStep` awaits the connector in process. The `RunStore.run(request)` async context serializes concurrent calls with the same run ID. It yields the previous result or holds the run lock until the current call exits.
2. Load the committed generation and any cursor for this window. Fetch outside the connector write lock. A repeated or missing continuation token on an unfinished page is an error.
3. Write and verify bodies and metadata under the local lock. A source revision with different content must fail. A saved but uncommitted resource can still be a new change.
4. Compare the checkpoint generation under the instance lock. Retry on a competing write. Publish a complete page record using a temporary file and atomic replacement. Advance the anchor only through contiguous confirmed coverage. Retain uncovered intervals.
5. Persist final metadata and the event together. With the collection preset, recovery checks unresolved runs at startup and every minute. Skip held locks. If a run exited without a final record, reconstruct its counts and gaps from the committed pages and record `interrupted`. Reissue the same interval under a new key to fill the gaps.
6. Attempt delivery separately. The outbox tracks pending events, the hook deduplicates by event ID, and a durable receipt confirms delivery. Failures back off. After eight failed deliveries the receipt enters `dead_letter`. Do not download data again to repair delivery.

The page journal and cleanup records are authoritative. Removing the derived SQLite index in a stopped test workspace exercises rebuilding on the next lookup. `collection_get` with a cursor returns page summaries without exposing provider continuation tokens. This implementation uses single-machine file locks. A distributed backend needs equivalent conditional writes and serialization.

## 4. One outcome and event

```json
{
  "schema_version": 1,
  "event_id": "collection.finished/0123456789abcdef0123456789abcdef",
  "type": "collection.finished",
  "metadata": {
    "run_id": "0123456789abcdef0123456789abcdef",
    "connector": "cls",
    "mode": "backfill",
    "phase": "manual",
    "status": "partial",
    "started_at": "2026-12-14T08:00:00Z",
    "finished_at": "2026-12-14T08:01:12Z",
    "requested": ["2026-12-12T00:00:00Z", "2026-12-14T00:00:00Z"],
    "covered": [["2026-12-12T00:00:00Z", "2026-12-13T00:00:00Z"]],
    "gaps": [["2026-12-13T00:00:00Z", "2026-12-14T00:00:00Z"]],
    "pages": 1,
    "created": 2,
    "reused": 1,
    "manifest": "runs/0123456789abcdef0123456789abcdef/pages",
    "error": {"code": "TimeoutError", "retryable": true}
  }
}
```

The manifest is a logical reference by run ID. `created` counts first commits of versions and `reused` counts recognized versions. A delivery receipt is distinct from consumption.

| Status | Meaning |
| --- | --- |
| `succeeded` | Requested coverage complete with new committed versions |
| `unchanged` | Coverage complete with no new versions |
| `partial` | A useful committed result exists alongside gaps or an error |
| `failed` | The requested work could not establish useful coverage |
| `cancelled` | Cancellation ended the attempt, with committed progress retained |

## 5. Cleanup

Default cleanup is a preview with a 100-item batch. Without a configured retention period it selects nothing. A candidate must be explicitly replayable, expired, linked only to consumed runs and still match the stored version and digest. Protect source originals, edited files, unrecognized files and other connectors.

An execution records intent, verifies again under the write lock and removes only the verified body, metadata and empty item directory. Keep the retired version key so overlapping collection cannot silently recreate the copy. Missing content without a retirement record is an integrity issue. There is no public restore operation in this version. Review interrupted deletion intents before further maintenance. Keep historical page records and checkpoints independent of body retention.
