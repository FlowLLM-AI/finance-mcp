# Tushare guide

[中文](../../zh/tushare/overview.md)

Start with daily bars for one completed A-share session, then choose a view for your question. Use the local trading calendar and security roster for each market.

[Browse 286 APIs](catalog.md) · [Explore the schedule](schedule.md) · [Workspace layout](workspace.md) · [Retention](storage.md) · [Data pitfalls](pitfalls.md)

| Task | Where to start |
| --- | --- |
| Query an existing archive | Skip the downloads. Use the saved partition key in the last two commands below. |
| Collect your first session | Set up both credentials, then run the full example. |
| Investigate a missing symbol | Check the [market calendar and listings](stocks.md) before running another download. |

![55 dedicated rules and 231 on-demand APIs](../../figure/tushare-map.svg)

## Download and verify one session

Follow the [quickstart](../quickstart.md) and set `TUSHARE_TOKEN` before starting the service in terminal A. All 13 Tushare schedules are enabled by default and skip collection without a provider token. Reading local partitions needs no provider token.

Direct requests use the [default endpoint](../configuration.md). For a separate [relay](../../../scripts/tushare_proxy.py), install `httpx python-dotenv starlette uvicorn` in its own environment. The relay’s private `.env` beside the script names the upstream endpoint. The collector’s `TUSHARE_BASE_URL` points to the relay’s `/tushare` route. Both use the same `TUSHARE_TOKEN`. Anyone who knows that token can submit upstream requests through the relay. Restrict access and use HTTPS across networks.

Save [operations.yaml](../../examples/operations.yaml) and keep only the Tushare operations below. Set `FINANCE_MCP_TOKEN` in both terminals, then start the service with `finance-mcp start config=operations.yaml`. Run these commands in terminal B. Replace all three dates with the same completed session.

```bash
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

For `daily`, a true `complete` means the file passed checksum verification and has no flagged key conflicts. Check dates, counts and symbols separately. Distinguish a closed market, a suspension, a pending update and a failed download.

## Record the evidence

For a reproducible check, record the partition key along with `partition.revision` from coverage. Ensure the read returns the same revision. If collection published between calls, repeat both queries. Record the selected columns and view with the result.

- `partition=null` indicates that coverage could not resolve the requested partition. Check [storage and the partition key](workspace.md) before downloading.
- A conflict in the raw partition can block reads. Inspect [conflicting keys](storage.md) and choose a view that fits the question. Do not silently discard conflicting rows.

## Which view should I use?

Check `tushare_coverage` first. Then call `tushare_read` with the same `dataset`, `partition` and `view`. Coverage returns `complete` and reads return `rows`. Both describe the result in `partition`. With `--json`, these fields appear inside `answer`.

| Question | `view` | What to check |
| --- | --- | --- |
| What did the file originally contain? | `raw` (default) | The partition’s `revision`. Reads reject `status=conflicted` by default |
| [Is this minute complete after repairs?](realtime.md) | `combined` | For example, check `missing` for `rt_min_0930` after filling gaps by symbol and bar time |
| [Which securities traded by this minute?](realtime.md) | `traded` | For example, `first_slot` for `rt_etf_min_1030` gives the first observed minute with positive volume |
| [Is this auction quote for a stock or an ETF?](storage.md) | `classified` | Check `sources`, `conflict_codes` and `unclassified` after matching two feeds to two rosters |
| [Which daily rows remain after excluding conflicting keys?](storage.md) | `unambiguous` | Only for daily datasets with declared keys. Report the number of omitted rows in `excluded_rows` |
| [Which US fields agree?](storage.md) | `consensus` | Read shared values and check `conflict_fields` for fields set to null |
| [Which premarket fields or prices need review?](storage.md) | `quality` | Check `quality_flags` and the time each reference became available |

Views leave stored records intact. Repairs and roster updates can change later results. For backtests, save the output and verify which records had arrived by the cutoff.

## Backtests and joins

- Manual downloads count `days` calendar days back from `day` in Shanghai, including that date. Use `trade_cal`, `stock_basic` and `namechange` to reconstruct listings and names. Check when a report was announced before using it in a backtest. It may have been released after the period ended.
- Shanghai and Shenzhen stock minutes depend on that session’s `daily`. ETFs require `fund_daily` and `etf_basic`. Fill those tables first and check timestamps per security and session. See [stock minutes](stocks.md) and [ETFs](etf.md).
- Before joining daily, minute and live data, check each API’s volume units, turnover units and price adjustments. Keep the raw values and compare on a common basis. Fill a 09:30 gap only with a [bar from that minute](realtime.md).
- Check `partition.status`. Investigate [conflicting records](storage.md) when it is `conflicted`. Save the query and `revision` to reproduce the read while that version remains available.

## Choose a market

[Stocks](stocks.md) · [ETFs](etf.md) · [Domestic indices](indices.md) · [Hong Kong](hk.md) · [US and global indices](us-global.md)

For intraday data see [live minutes](realtime.md). Review [quota and protected hours](limits.md) before bulk collection. The [component guide](../data.md) covers index lists and custom rules.
