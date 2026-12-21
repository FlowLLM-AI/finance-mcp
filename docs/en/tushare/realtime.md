# Live minutes and repairs

[中文](../../zh/tushare/realtime.md)

**A complete minute can include securities with no trades.** A stock with zero volume at 09:30 and its first trade at 09:32 counts toward 09:30 coverage. It joins the traded list at 09:32.

## Inspect a session

```bash
finance-mcp tushare_coverage dataset=rt_min_0930 'partition="20261221"' view=combined
finance-mcp tushare_read dataset=rt_min_0930 'partition="20261221"' view=combined limit=5
finance-mcp tushare_read dataset=rt_min_1030 'partition="20261221"' view=traded limit=5
```

For ETFs replace `rt_min` with `rt_etf_min`. Both jobs accept the views below. Only `tushare_read` accepts `offset` and `limit` for pagination.

| view | Result | Scope of `complete` |
| --- | --- | --- |
| `raw` (default) | [Original window](workspace.md) | Original rows for that minute |
| `combined` | Original rows with gaps filled by symbol and actual bar time | The requested minute after repairs |
| `traded` | Symbols with any positive volume through the requested minute and their first observed trading minute, `first_slot` | Every expected bar from 09:30 through that minute, including zero volume |

The last two views require permission to read both the feed and repairs. They combine published files at read time, including later repairs for earlier bars. Check `complete` with `tushare_coverage`. Partition fields `expected` and `received` count symbol-minute pairs. `missing` lists symbols with gaps and `rows` counts results before pagination. Gaps can hide trades or delay the observed first trade.

`combined` and `traded` require the session roster in `.state/<api>/YYYYMMDD/universe.json`, where `<api>` is `rt_min` or `rt_etf_min`. If the roster is missing or empty, coverage returns `complete=false` and `partition=null`, and reads return `not_found`. Published windows remain available with `raw`.

**Backtests**　Both `combined` and `traded` can include morning bars repaired after a 10:05 cutoff. The `first_slot` field indicates bar time. It cannot establish when the record arrived.

## Collection order

1. Check the roster at 09:00. On the first run after opening, freeze the Shanghai and Shenzhen listings from `stock_basic` and `etf_basic` separately, including suspended securities. Request `rt_k` and `rt_etf_k` manually.
2. From 09:30 to 11:30 and 13:01 to 15:00, fetch up to 300 symbols per batch and retry missing codes. Publish immediately when complete. At second 57, save available valid rows and report outstanding codes.
3. Starting the next minute, combine gaps per symbol into one `rt_min_daily` or `rt_etf_min_daily` request. A late start recovers earlier windows the same way. Lunch runs repairs only. Reconcile remaining gaps at 15:05. Stocks and ETFs share the [request quota](limits.md).

Prices, volume and amount must be finite and nonnegative, with a positive close. Except at 09:30, the open and close must fall within the reported range. Repairs continue each minute from 15:01 through 15:04. The final check at 15:05 reports `complete` if all slots are present. Otherwise the job fails with `incomplete`, the number of missing bars in `remaining` and affected symbols in `missing`. Original and repair files remain available.
