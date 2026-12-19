# Job reference

[中文](../zh/tools.md)

Run `finance-mcp start`, then `finance-mcp help` in another terminal to list available jobs. Remote Tushare downloads and partition queries require authentication. The remote CLI, HTTP paths and default MCP tools share the job name. The JSON body contains only job arguments. See [four interfaces](api.md).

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

## Historical and real-time Tushare data

Install the development build from the repository root. Set `TUSHARE_TOKEN` and a private `FLOWLLM_TOKEN` on the server. Only the data service needs the provider token. `TUSHARE_RPM` defaults to 180 requests per process per minute. Provider permissions, credits and endpoint limits still apply.

```sh
python -m pip install .
finance-mcp start workspace_dir="$HOME/market/finance" jobs.tushare_daily_cron.enabled=true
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

- `tushare_catalog` lists the bundled [catalog](../../finance_mcp/tushare/catalog.json). The `docs` field contains [Tushare documentation](https://tushare.pro/document/2) page IDs. Its 287 logical names include frequency variants and VIP calls. There are 54 specialized contracts and a generic adapter for the remaining entries. Availability depends on the account. Install `python -m pip install '.[bar]'` to use `pro_bar`.
- Historical `days` counts backwards from `day` inclusive in Shanghai time. Static tables run once. Real-time calls accept today only. Minute collection checks exact symbol and timestamp grids for Shanghai and Shenzhen, excluding Beijing listings. ETF checks also require `etf_basic` and `fund_daily`. Complete chunks survive an interruption. Inspect `metadata.failures` after a failed batch.
- Under `<workspace_dir>/<resource_dir>/tushare/<dataset>/<partition>/`, `latest.json` points to content-addressed Parquet. Select `static`, a date or the returned `day` key for a parameterized call. `tushare_read` accepts `columns`, `offset` and `limit` up to 2,000 rows. `tushare_coverage` verifies the selected file.
- [Schedules](../../finance_mcp/builtin/config/default.yaml) default to off. `tushare_daily_cron` refreshes reference tables and seven days of history at 16:00 and 20:00. `tushare_reference_cron` refreshes reference tables in the morning. `tushare_open_cron` fetches limits at 09:26. `tushare_minutes_cron` collects closed 15-minute bars. `tushare_minute_repair_cron` collects one-minute data at 22:00. `tushare_live_cron` and `tushare_etf_cron` capture stock and ETF opening snapshots and closed 15-minute windows. They need a trading calendar and security master and reject coverage below 80%. For other APIs, reuse `tushare_download` in cron_steps with `batch.datasets` and `batch.params`.
- Use `tushare_read dataset=rt_0945` with a trading date as partition to read a scheduled window. Reads require the matching opening or minute API permission.
- A custom minute query requires `params.ts_code` and accepts `freq`, `start_date` and `end_date`. Its results stay separate from complete daily partitions.
