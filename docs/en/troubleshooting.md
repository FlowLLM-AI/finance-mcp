# Diagnose missing data

[中文](../zh/troubleshooting.md)

Start in the same terminal as your client. These calls use the running service and leave your reading position unchanged.

```sh
finance-mcp health_check
finance-mcp help name=news_read
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

## Does the client reach the right service?

| Symptom | Check | Action |
| --- | --- | --- |
| Connection fails | Check `finance-mcp daemon status` in the launch directory | Match `FINANCE_MCP_URL` to the host and port in [configuration](configuration.md) |
| Authentication fails | Check whether both processes have the intended service token | Set `FINANCE_MCP_TOKEN` on the client. Keep provider keys with the collector |
| Catalog works but a job is absent | Check `finance` and the job’s `expose` setting | The only public Tushare job by default is `tushare_catalog`. [Choose the minimum jobs](tushare/overview.md) |
| SDK and CLI disagree | Compare the SDK workspace with the service's absolute root | Point the SDK at the [same files](api.md) or query the intended service |

## Is an empty result expected?

- `ready=true` confirms the service can answer. If `cls.last_success` is null, check [schedules](configuration.md) and provider errors before retrying.
- A recent `last_success` can accompany zero rows. Remove date filters, then restore them one by one. `end` excludes the named day. Check `as_of` with a time zone.
- `insufficient_history` means the archive has no receipt for that source by the cutoff. [Reproduce the boundary offline](replay.md).
- A named consumer with no unread rows can return an empty page. Try `news_read` to inspect the snapshot without moving the cursor.

## Which repair can you verify?

| Evidence | Safe next check |
| --- | --- |
| News `possible_gap` | Check [history support](news.md) and compare adjacent polls |
| Missing BTC minute | Repeat [coverage](downloads.md) on the same UTC interval after a targeted download |
| Empty Tushare view | Confirm the partition, roster and [view requirements](tushare/storage.md) before another request |
| Partial batch | Inspect `metadata` with `--json` and retry only failed targets within [quota](tushare/limits.md) |

For a reproducible report, include the job, sanitized parameters, time zone, status and expected result. Omit tokens and downloaded rows.
