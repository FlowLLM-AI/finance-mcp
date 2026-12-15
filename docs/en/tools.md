# Tool reference

[中文](../zh/tools.md)

Use `finance-mcp help name=data_list` against a running server to see its input schema. HTTP uses `POST /JOB` with a JSON object. MCP uses the same arguments. Enable the [manual configuration](../../examples/manual.yaml) for authenticated collection and inbox calls.

## Application jobs

| Job | Required | Optional | Return value or effect |
| --- | --- | --- | --- |
| `data_notes` | — | `provider`, `dataset`, `language` | Catalog or Markdown notes. A dataset requires a provider. Default language is English. |
| `data_list` | `connector` | `start`, `end`, `limit`, `cursor` | Saved versions in descending publication order, 50 per page by default. |
| `data_read` | `connector`, `source_id`, `revision` | — | Verified contents for one key. |
| `dashscope_search` | `query` | — | Authenticated web search with model output and source information. |
| `collect` | `connector`, `request_key` | `mode`, `start`, `end`, `days`, `rescan` | Run a collection and return its metadata. |
| `collection_get` | `run_id` | `cursor`, `limit` | Inspect outcome and delivery. Pass `cursor=0` for the first page of the manifest. |
| `inbox_list` | — | `limit`, `unread` | Newest unread events by default. |
| `inbox_ack` | `event_id` | — | Acknowledge consumption of one event. |
| `cleanup` | `connector` | `dry_run`, `limit` | Local preview by default. Requires a retention policy. |

## Read a result

`success` describes the call. On failure inspect `metadata.error.code`. For a collection always check the run status too. A partial run can return `success=true`.

A new workspace returns the following for `data_list connector=daily`. The two coverage lists are clipped to the requested range. The example omits execution IDs and timing.

```json
{
  "success": true,
  "answer": {
    "items": [],
    "next_cursor": null,
    "covered": { "backfill": [], "incremental": [] }
  },
  "metadata": { "job": "data_list", "notes": { "provider": "tushare", "dataset": "daily" } }
}
```

Pass `metadata.notes` to `data_notes` and `items[i].key` to `data_read`. Use `next_cursor` only with the same connector and filters. See [the SDK](agents.md#python-sdk) for an example.
