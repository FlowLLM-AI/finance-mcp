# Job reference

[中文](../zh/tools.md)

Run `finance-mcp start`, then `finance-mcp help` in another terminal to list available jobs. The default service publishes all three data jobs. The remote CLI, HTTP paths and default MCP tools share the job name. The JSON body contains only job arguments. See [four interfaces](api.md).

## Data jobs

| Job | Required | Optional | Contents of `answer` |
| --- | --- | --- | --- |
| `cls_news_download` | — | `days`, `start`, `end` | Article counts in `inserted`, `updated` and `unchanged` |
| `cls_news_read` | — | `days`, `start`, `end`, `consumer`, `limit` | Local articles in `items` |
| `binance_klines_download` | — | `symbol`, `days`, `start`, `end` | `symbol`, `interval` (`1m`), fetched `rows` and written `files` |

## Parameters

| Field | Accepted value | Default and behavior |
| --- | --- | --- |
| `start` and `end` | Two `YYYY-MM-DD` dates with `start < end` | Includes the first day, excludes the end day. Shanghai dates for news, UTC for candles |
| `days` | Integer 1–3660, used instead of both dates | News counts calendar days including today. Candles use the last N × 24 hours |
| `symbol` | 2–32 uppercase letters or digits | `BTCUSDT`. The provider must list the pair |
| `limit` | Integer from 1 to Python’s `sys.maxsize` | At most 50 articles by default |
| `consumer` | Name of 1–128 characters | Omit to preview. A name saves the next position by date in the current workspace |

In JSON, send `days` and `limit` as integers, for example `{"days":1,"limit":5}`. Use date strings for `start` and `end`.

Without a date range, downloads start with 24 hours and later run incrementally. Reads search all saved dates up to the limit.

```sh
finance-mcp cls_news_read limit=5
finance-mcp cls_news_read consumer=desk limit=50
```

Both reads return `{"items": []}` in `answer` when the workspace is empty. With data present the second call advances `desk`. See [news ordering](news.md) and [candle files](klines.md).

## When a call fails

Check `success` before using `answer`. For a failed job, inspect `metadata.error.code` and check `metadata.error.retryable` before retrying. A transport failure can occur before any job runs.

| Symptom | What to check |
| --- | --- |
| `invalid_request` | Check the field names, both date boundaries and whether `days` was mixed with dates |
| `provider_http_400` | The provider rejected the request. Check the trading pair and date range before trying again |
| `invalid_kline` | A candle has invalid prices, volumes or trade count. Retry the affected range after the source corrects it |
| `invalid_cls_news` | The source returned an invalid article or timestamp. The download did not write this batch |
| `provider_busy` or `provider_unreachable` | Check source connectivity. Retry later with a small, fixed range |
| `incomplete_cls_page` or `incomplete_klines` | The provider returned an incomplete page or minute sequence. Verify the requested period and retry it |
| HTTP 401 | Authentication is enabled. Check `FLOWLLM_TOKEN` for the CLI or the Bearer token for HTTP and MCP |
| HTTP 404 or missing MCP tool | Check the address, job name, `enable_serve`, MCP allowlist and role grants |

For the installed schema, run `finance-mcp help name=cls_news_read`. The [default configuration](../../finance_mcp/builtin/config/default.yaml) also defines two optional schedules.

[Configuration](configuration.md) · [Documentation](index.md)
