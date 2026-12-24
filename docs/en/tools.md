# Job reference

[中文](../zh/tools.md)

Choose the operation before its parameters. A catalog lists definitions, a read uses local data and a download contacts a provider. See [download management](downloads.md) for recovery.

Use `finance-mcp help` for the caller’s [available jobs](api.md). Remote downloads, real-time requests and Tushare partition queries need authentication. Local jobs use `finance-mcp run …`.

## Choose an operation

| Action | News and calendars | Markets | Tushare |
| --- | --- | --- | --- |
| Discover | `news_catalog` | `market_catalog` | `tushare_catalog` |
| Read local | `news_read` | `market_read` | `tushare_read` |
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
| `news_read` | `source` | `days`, `start`, `end`, `limit`, `as_of`, `scheduled_day`, `consumer`, `cursor` | `items`, `next_cursor` |

Use `days` (1–3660) or `start` inclusive and `end` exclusive in `YYYY-MM-DD` format. For partially failed batches, inspect `metadata.completed` and `metadata.failures`. See [news](news.md) and [market data](klines.md) for time zones, pagination and examples.

## Historical and real-time Tushare data

Install the development build from the repository root. Set `TUSHARE_TOKEN` and a private `FLOWLLM_TOKEN` on the server. Only the data service needs the provider token. `TUSHARE_RPM` defaults to 300 requests per account and workspace per minute. Provider permissions, credits and endpoint limits still apply.

```sh
python -m pip install .
finance-mcp start workspace.root="$HOME/market/finance"
```

Use the same service token in a second terminal. Review the catalog first. Downloads consume quota.

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic","namechange"]'
finance-mcp tushare_download 'datasets=["daily","adj_factor","stk_limit","index_weight","daily_basic","bak_basic"]' 'day="20261218"' days=7
finance-mcp tushare_download 'datasets=["stk_mins"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

- `tushare_catalog` lists the bundled [catalog](../../finance_mcp/components/tushare/catalog.yaml). The `docs` field contains [Tushare documentation](https://tushare.pro/document/2) page IDs. Its 286 logical names include frequency variants and VIP calls. There are 55 specialized contracts and a generic adapter for the remaining entries. Availability depends on the account.
- Historical `days` counts backwards from `day` inclusive in Shanghai time. Static tables run once. Real-time calls accept today only. Historical minute collection checks exact symbol and timestamp grids for Shanghai and Shenzhen, excluding Beijing listings. ETF checks also require `etf_basic` and `fund_daily`. Complete chunks survive an interruption. Inspect `metadata.failures` after a failed batch.
- [Files](tushare/storage.md) are grouped by market, session and API. Read with `static`, the date or the returned `day`. Set `columns`, `offset` and `limit` (up to 2,000 rows).
- The default configuration loads `presets: [tushare]`. A custom `presets` list replaces that default. Use `presets: [tushare, operations]` to load both.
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
| HTTP 404 or missing MCP tool | Check `/jobs/<job>`, the job name, `exposure`, authentication and role grants |

Check `finance-mcp help name=news_read` and [schedule settings](configuration.md).

[Configuration](configuration.md) · [Documentation](index.md)
