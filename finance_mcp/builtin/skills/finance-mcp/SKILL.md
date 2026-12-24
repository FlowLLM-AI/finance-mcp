---
name: finance-mcp
description: Use Finance MCP to look up financial news, release calendars, BTC, commodities and Tushare data. Check for gaps, download missing data and request live quotes via CLI or MCP.
---

# Finance MCP

## Check access

Use the running service. Check `answer.ready` and the commands available to this account. For a guide filtered by current permissions, run the third command.

```sh
finance-mcp health_check
finance-mcp help
finance-mcp build_skill language=en
```

Set `FLOWLLM_URL` for a custom service address. The default is `http://127.0.0.1:8080`. Keep `FLOWLLM_TOKEN` in the client environment and never print credentials. If a local service is needed, run `finance-mcp start` in the workspace parent. Default schedules contact providers at startup and may consume quota. Stop only an instance you started, using `finance-mcp daemon stop` from the launch directory.

## Read saved data

Check the relevant catalog before choosing a source, dataset or symbol. Replace the sample dates and symbols. Check `success` before using `answer`. Report the source, time range and any gaps.

### News and release calendars

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:05:00+08:00
```

Read `answer.items`. Use a timezone-aware `as_of` to exclude corrections received after the cutoff. For a one-off query omit `consumer` and `cursor`. A named `consumer` advances on read. To acknowledge after processing, start with `'cursor=""'` and save `answer.next_cursor` only on success. Use one subscription mode at a time and omit date filters and cutoffs.

### Market prices

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

Read `answer.rows`. For coverage inspect `answer.complete` and the missing intervals in `answer.days`. News and market queries accept either `days` or a range including `start` and excluding `end`. BTC minute bars use UTC days and daily bars use Shanghai days. Keep unfinished candles out of historical returns.

### Tushare

```sh
finance-mcp tushare_catalog
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
```

Remote checks and reads require authentication. Quote eight-digit dates as strings. Omit `partition` for static data. For a custom query use the returned `day` as the partition key. If `answer.partition.status` is `conflicted`, report the conflict and pause before joining rows. Verify dates, symbols and units separately.

Use the same `view` for coverage and reads. The default is `raw`. For live minutes, `combined` fills gaps in one window and `traded` lists symbols traded through that minute. Both can include later repairs. For stock and ETF auctions, use `classified` and check `missing` and `unclassified`. To exclude conflicting keys from keyed daily tables, use `unambiguous` and report `excluded_rows`. For US daily quotes, use `consensus` for shared values and check `conflict_fields`. Use `quality.post_close_references` only for after-close review of resumptions. Keep premarket gaps visible.

Use `view=quality` for premarket data, Hong Kong and US daily quotes, US ETF daily quotes and global indices. Check `partition.quality` and row-level `quality_flags`. Report excluded conflicts. Check `reference_observed_at` before using a premarket reference and keep it separate from the original. Use `partition.revision` to identify the file, `partition.refresh` for changes and `partition.repair` for documented corrections. Check `missing` and actual `trade_time` values before treating a snapshot as complete.

## Download and verify

Request updates or live quotes only when needed and authorized. Keep provider keys such as `TUSHARE_TOKEN` and `GOLD_API_KEY` on the server.

```sh
finance-mcp news_download 'sources=["cls"]'
finance-mcp market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

Only `cls` supports historical news downloads. Market `inserted` counts new rows. Tushare history counts backwards from and includes `day`. Inspect `metadata.error` and `metadata.failures`, retry only recoverable items and check coverage again.

## MCP access

Connect to `/mcp` by default. Use a Bearer token when required. Check the advertised tool names and preserve JSON types. The CLI command `finance-mcp news_read source=cls limit=5` corresponds to this tool call.

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

[Job reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/)
