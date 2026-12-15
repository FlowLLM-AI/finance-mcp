# Collect and backfill

[中文](../zh/collection.md)

Use [manual mode](../../examples/manual.yaml) to collect one interval. It disables automatic data downloads and keeps event delivery active. Set `FLOWLLM_TOKEN` in the server and client environments. For Tushare also set `TUSHARE_API_TOKEN` on the server.

```sh
finance-mcp start config=examples/manual.yaml
```

## Save one day of news

In a second terminal, create a request key and save the full reply. Dates without an offset use Shanghai time. The interval includes the first midnight and excludes the next.

```sh
REQUEST_KEY=$(python -c 'import uuid; print(uuid.uuid4().hex)')
REPLY=$(finance-mcp collect connector=cls mode=backfill start=2026-01-01 end=2026-01-02 request_key="$REQUEST_KEY")
printf '%s\n' "$REPLY"
```

Retry a lost response with the same key and arguments. A changed interval needs a new key. For a rolling range use `days=2` instead of the two date fields. Omit all three fields for `mode=incremental`.

## Inspect a run

```sh
RUN_ID=$(printf '%s\n' "$REPLY" | python -c 'import json, sys; print(json.load(sys.stdin)["metadata"]["run_id"])')
finance-mcp collection_get run_id="$RUN_ID" cursor=0
finance-mcp data_list connector=cls start=2026-01-01 end=2026-01-02
finance-mcp inbox_list
```

`collect` waits for the run. An accepted run has `metadata.run_id`. Invalid requests can fail before a run exists. In `collection_get` check `answer.metadata.status`, `covered` and `gaps`. Read `answer.delivery` separately. An inbox receipt says nothing about completeness.

| Status | Meaning |
| --- | --- |
| `succeeded` / `unchanged` | The requested interval is covered, with or without new versions. |
| `partial` / `failed` | Check `gaps` and `error`. Backfill the same fixed range with a new key to skip committed coverage. |
| `cancelled` | Committed pages survive cancellation. |

A worker restart interrupts in-process requests. Recovery finalizes interrupted runs and preserves committed pages. To inspect corrections in a covered interval, set `rescan=true` with a fresh backfill key. See [source rules](sources.md) and [scheduled operation](configuration.md).
