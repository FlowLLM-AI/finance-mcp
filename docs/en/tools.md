# Job reference

[中文](../zh/tools.md)

Choose the operation before its parameters. A catalog lists definitions, a read uses local data and a download contacts a provider. See [download management](downloads.md) for recovery.

Use `finance-mcp help` to see available jobs. The local CLI, remote CLI, HTTP and MCP honor `expose`. Manual downloads, live quotes and Tushare partition operations require [explicit configuration](configuration.md).

## Choose an operation

| Action | News and calendars | Markets | Tushare |
| --- | --- | --- | --- |
| Discover | `news_catalog` | `market_catalog` | `tushare_catalog` |
| Read local | `news_read` / `news_read_changes` | `market_read` | `tushare_read` |
| Download | `news_download` | `market_download` | `tushare_download` |
| Live | — | `market_realtime` | `tushare_realtime` |
| Verify | — | `market_coverage` | `tushare_coverage` |

For news and market data, `start=2026-12-15 end=2026-12-16` selects December 15. For a standard Tushare daily download, use `day="20261215"` and `days=1`. Read the saved result with `partition="20261215"`. Preserve the quotes around numeric strings in the shell examples below.

![Service and provider permissions](../figure/permissions.svg)

## Jobs

| Job | Required | Optional | Result |
| --- | --- | --- | --- |
| `market_catalog` | — | — | Datasets, default symbols, units and timezone |
| `market_download` | `datasets` | `symbols`, `days`, `start`, `end` | Counts and files per target |
| `market_realtime` | `dataset` | `symbols` | Open daily candle or metal quote |
| `market_read` | `dataset`, `symbol` | `days`, `start`, `end`, `columns`, `limit`, `offset` | `rows`, `versions` |
| `market_coverage` | `dataset`, `symbol` | `days`, `start`, `end` | `days`, `complete` |
| `news_catalog` | — | — | Sources, precision, history, gaps |
| `news_download` | `sources` | `days`, `start`, `end` | Counts by source |
| `news_read` | `source` | `days`, `start`, `end`, `limit`, `as_of`, `scheduled_day` | `items` and [`status`](replay.md) if the cutoff precedes all receipts |
| `news_read_changes` | `source`, exactly one of `consumer` or `cursor` | `limit` | `items`, `next_cursor` |

Use `days` (1–3660) or `start` inclusive and `end` exclusive in `YYYY-MM-DD` format. For partially failed batches, inspect `metadata.completed` and `metadata.failures`. See [news](news.md) and [market data](klines.md) for time zones, pagination and examples.

`news_read` and `news_read_changes` return 50 records by default, up to 2,000. `market_read` returns 2,000 rows by default, up to 10,000. `offset` starts at zero. Check `versions` across pages if a scheduled update may have changed a file.

## Historical and real-time Tushare data

The [request models](../../finance_mcp/plugins/finance/steps/tushare/base.py) distinguish a dataset batch from a partition selection.

| Job | Required | Optional and defaults |
| --- | --- | --- |
| `tushare_catalog` | None | None |
| `tushare_download` / `tushare_realtime` | `datasets` (nonempty list) | `day`, `days=1`, `params={}`. Check the dataset's permitted window |
| `tushare_coverage` | `dataset` | `partition=static`, `view=raw`, `reference_as_of` |
| `tushare_read` | `dataset` | Selection fields above plus `columns`, `offset=0`, `limit=100`, `allow_conflicts=false` |

Set up both credentials in the [first Tushare query](tushare/overview.md) and check [account limits](tushare/limits.md). These additional calls request several historical datasets, minute bars and live quotes. Run only the jobs you have published and need. Each provider request uses quota.

```sh
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic","namechange"]'
finance-mcp tushare_download 'datasets=["daily","adj_factor","stk_limit","index_weight","daily_basic","bak_basic"]' 'day="20261218"' days=7
finance-mcp tushare_download 'datasets=["stk_mins"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

- `tushare_catalog` lists the bundled [catalog](../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml). The `docs` field contains [Tushare documentation](https://tushare.pro/document/2) page IDs. Its 286 logical names include frequency variants and VIP calls. There are 55 specialized contracts and a generic adapter for the remaining entries. Availability depends on the account.
- Historical `days` counts backwards from `day` inclusive in Shanghai time. Static tables run once. Real-time calls accept today only. Historical minute collection checks exact symbol and timestamp grids for Shanghai and Shenzhen, excluding Beijing listings. ETF checks also require `etf_basic` and `fund_daily`. Complete chunks survive an interruption. Inspect `metadata.failures` after a failed batch.
- [Files](tushare/storage.md) are grouped by market, session and API. Read with `static`, the date or the returned `day`. Set `columns`, `offset` and `limit` (up to 2,000 rows).
- Use integers for `days`, `offset` and `limit`. Pass `allow_conflicts` as a boolean, either `true` or `false`.
- [Schedules](tushare/schedule.md) are on by default. Fetch calendars and listings first. The 20:30 job covers two sessions. Live jobs collect one-minute bars.
- `tushare_coverage` and `tushare_read` support [seven views](tushare/overview.md). The default is `view=raw`. Use `combined` or `traded` for live minutes, `classified` for auctions and `unambiguous` for keyed daily tables. Use `consensus` for matching US fields and `quality` for premarket or price checks. Only `tushare_read` accepts `allow_conflicts=true` to inspect conflicting raw rows.
- A custom minute query requires `params.ts_code` and accepts `freq`, `start_date` and `end_date`. Its results stay separate from complete daily partitions.

### Download historical minutes manually

For full sessions, omit `params` and use the names below. The 20:30 schedule requests all four download names.

| Market | Name in `tushare_download` → `datasets` | `dataset` for coverage and reads |
| --- | --- | --- |
| Stocks | `stk_mins_1min` | `stk_mins_1min` |
| Stocks | `stk_mins` | `stk_mins_5min` · `stk_mins_15min` |
| ETF | `etf_mins_1min` | `etf_mins_1min` |
| ETF | `etf_mins` | `etf_mins_5min` · `etf_mins_15min` |

## When a call fails

For the full CLI response, add `--json`. Check `success` before using `answer`. For a failed job, inspect `metadata.error.code` and check `metadata.error.retryable` before retrying. A transport failure can occur before any job runs.

| Symptom | What to check |
| --- | --- |
| `invalid_request` | Check the field names, both date boundaries and whether `days` was mixed with dates |
| `provider_http_400` | The provider rejected the request. Check the trading pair and date range before trying again |
| `invalid_kline` | A candle has invalid prices, volumes or trade count. Retry the affected range after the source corrects it |
| `invalid_cls_news` | The source returned an invalid article or timestamp. The download did not write this batch |
| `provider_busy` or `provider_unreachable` | Check source connectivity. Retry later with a small, fixed range |
| `incomplete_cls_page` or `incomplete_klines` | The provider returned an incomplete page or minute sequence. Verify the requested period and retry it |
| HTTP 401 | Authentication is enabled. Check `FINANCE_MCP_TOKEN` for the CLI or the Bearer token for HTTP and MCP |
| HTTP 404 or missing MCP tool | Check the plugin selection, job name, `expose` and MCP prefix |

Check `finance-mcp help name=news_read` and [schedule settings](configuration.md).
