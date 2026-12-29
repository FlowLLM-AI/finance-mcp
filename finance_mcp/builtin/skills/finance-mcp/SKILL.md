---
name: finance-mcp
description: Use Finance MCP to look up financial news, release calendars, BTC, commodities and Tushare data. Check for gaps, download missing data and request live quotes via CLI or MCP.
---

# Finance MCP

## Check access

Use the running service. Call only jobs listed by `help`. Inspect a job’s arguments before using it.

```sh
finance-mcp health_check
finance-mcp help
finance-mcp help name=news_read_changes
```

Use `FINANCE_MCP_URL` to override `http://127.0.0.1:8080`. Keep `FINANCE_MCP_TOKEN` in the environment. Never print credentials. To run locally, use `finance-mcp start` in the workspace parent. Startup contacts providers and may consume quota. Stop only your own instance with `finance-mcp daemon stop` from that directory.

## Read saved data

Choose a source and symbol from the catalog. Replace sample dates. CLI paths below refer to the default output. Add `--json` for `success`, `answer` and `metadata`. Check success and disclose gaps.

### News and release calendars

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:05:00+08:00
finance-mcp news_read_changes source=cls 'cursor=""' limit=5
finance-mcp news_read_changes source=cls consumer=desk limit=5
```

- `news_read` returns one version per article in `items`, newest publication first. It preserves progress. Use a timezone-aware `as_of` to exclude later arrivals and corrections. Report `insufficient_history` when no receipt exists by the cutoff. For an empty list alone, report no matching records and check the dates and collection status. Verify calendar announcements separately.
- `news_read_changes` follows local receipt order. Omit date filters and choose one mode. Start with an empty `cursor` and save `next_cursor` after processing, or pass a `consumer` to advance that reader on a nonempty batch. Use a distinct name for each independent reader.

### Market prices

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

Check `rows`, `complete` and gaps in `days`. For news and prices, pass `days` or a range from `start` inclusive to `end` exclusive. BTC minute dates use UTC, daily bars use Shanghai time. Exclude open bars from historical returns.

### Tushare

```sh
finance-mcp tushare_catalog
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
```

Only the catalog is public by default. Quote dates as strings. Omit `partition` for static data or use the returned `day` for custom queries. Verify dates, symbols and units. If `partition.status` is `conflicted`, report it before joining.

Match the coverage and read `view`. Default to `raw`.
- Live minutes — `combined` includes repairs, `traded` lists symbols traded through that minute. Both can include later data. Check `missing` and actual `trade_time`.
- Auctions — `classified` distinguishes stocks and ETFs. Check `missing` and `unclassified`.
- Keyed daily tables — `unambiguous` excludes conflicts. Report `excluded_rows`. For US daily consensus check `conflict_fields` with `view=consensus`.
- Premarket, HK and US daily stocks, US ETFs and global indices — inspect `partition.quality`, `quality_flags` and excluded conflicts with `view=quality`. Check `reference_observed_at`. Keep references separate from originals and `quality.post_close_references` out of premarket results.

For a single archive file record `partition.revision`. Check `partition.refresh` for changes and `partition.repair` for corrections. Save `partition.sources` for `classified`. For `combined` and `traded`, retain the query time, arguments and result because there is no single revision.

## Download and verify

These jobs are hidden by default. Use only when requested and published. A service token cannot expose hidden jobs. Keep `TUSHARE_TOKEN` and `GOLD_API_KEY` on the server.

```sh
finance-mcp news_download 'sources=["cls"]'
finance-mcp market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

Only CLS supports news backfills. Market `inserted` counts new rows. Tushare counts backwards including `day`. Check `metadata.error` and `metadata.failures`, retry only recoverable items and recheck coverage.

## MCP access

Use `/mcp` with a Bearer token if required. Match advertised names and JSON types. For `finance-mcp news_read source=cls limit=5` send the following call.

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

[Job reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/)
