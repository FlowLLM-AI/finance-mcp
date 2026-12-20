# Live minutes and repair

[中文](../../zh/tushare/realtime.md)

A published window can still miss securities. Check `expected`, `coverage` and `missing` before deciding whether the opening snapshot or a later minute needs repair.

Opening snapshots and actual 09:30 bars are separate. Stocks and ETFs track coverage independently under a [shared quota](limits.md). Only listed Shanghai and Shenzhen securities participate.

See the [workspace layout](workspace.md) for snapshot, bar and repair paths and read examples.

## Each minute

1. At 09:30 request `rt_k` and `rt_min` concurrently. ETFs use `rt_etf_k` and `rt_etf_min`. Accept same-day snapshots with valid timestamps and positive open and previous close. Retry before 09:40.
2. From 09:31 to 11:30 and 13:01 to 15:00 fetch the latest closed minute in batches of up to 300. Retry missing symbols. Publish immediately at full coverage or after 45 seconds at 80% or better. Inspect `coverage`, `expected` and `missing` for partial results.
3. On restart or a missed minute, combine gaps per symbol into a single `rt_min_daily` or `rt_etf_min_daily` call. Lunch runs repairs only. Reconcile at 15:05. Store repaired rows separately so the original window remains available.

## Example

A 10:15 start captures the current minute and repairs through 10:14. In a replay of 1,080 rows for 24 symbols, three gaps across two symbols required two requests. A complete day needs none. See [stocks](stocks.md) for suspensions. Opening latency and post-close availability still need live validation.
