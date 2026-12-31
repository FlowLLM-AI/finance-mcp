# Live minutes and repairs

[中文](../../zh/tushare/realtime.md)

**A complete minute can include securities with no trades.** A stock with zero volume at 09:30 and its first trade at 09:32 counts toward 09:30 coverage. It joins the traded list at 09:32.

## Inspect a session

Use a service with [Tushare queries enabled](overview.md) and substitute an archived session. Check the single 09:30 window, then the set of symbols traded through 10:30. In each pair, match `dataset`, `partition` and `view` between coverage and read.

```bash
finance-mcp tushare_coverage dataset=rt_min_0930 'partition="20261221"' view=combined
finance-mcp tushare_read dataset=rt_min_0930 'partition="20261221"' view=combined limit=5

finance-mcp tushare_coverage dataset=rt_min_1030 'partition="20261221"' view=traded
finance-mcp tushare_read dataset=rt_min_1030 'partition="20261221"' view=traded limit=5
```

For ETFs replace `rt_min` with `rt_etf_min`. Both jobs accept the views below. Only `tushare_read` accepts `offset` and `limit` for pagination.

| view | Result | Scope of `complete` |
| --- | --- | --- |
| `raw` (default) | [Original window](workspace.md) | Original rows for that minute |
| `combined` | Original rows with gaps filled by symbol and actual bar time | The requested minute after repairs |
| `traded` | Symbols with any positive volume through the requested minute and their first observed trading minute, `first_slot` | Every expected bar from 09:30 through that minute, including zero volume |

The last two views read both the feed and repairs. They combine published files at read time, including later repairs for earlier bars. Check `complete` with `tushare_coverage`. Partition fields `expected` and `received` count symbol-minute pairs. `missing` lists symbols with gaps and `rows` counts results before pagination. Gaps can hide trades or delay the observed first trade.

`combined` and `traded` require the session roster in `.state/<api>/YYYYMMDD/universe.json`, where `<api>` is `rt_min` or `rt_etf_min`. If the roster is missing or empty, coverage returns `complete=false` and `partition=null`, and reads return `not_found`. Published windows remain available with `raw`.

`combined` and `traded` [merge several windows](../../../finance_mcp/plugins/finance/data/tushare/query/live.py). Their `partition` has no single `revision`. Save the time, parameters and actual result for later review. While repairs are arriving, `received` and `missing` can change between coverage and read.

**Backtests**　Both `combined` and `traded` can include morning bars repaired after a 10:05 cutoff. The `first_slot` field indicates bar time. It cannot establish when the record arrived.

## Comparing live and historical bars

[T28](pitfalls.md#t28-live-and-historical-bars-can-allocate-the-same-daily-volume-to-different-minutes) and [T29](pitfalls.md#t29-aggregation-can-hide-turnover-outside-the-price-range) cover differences in the minute assigned to a trade and the consistency of price, volume and turnover within a bar. A result of `complete=true` means the applicable coverage checks passed. Run the comparisons below separately.

| Purpose | Inputs to retain |
| --- | --- |
| Replay an intraday signal | Live windows and repairs received by the decision time. Flag cases where missing arrival times prevent reconstruction |
| Research historical data after the close | Native historical bars at the required frequencies, with pinned revisions and query times |
| Investigate discrepancies | Both original series, repair sources, observation times and file hashes. Store comparisons separately |

First check the original live window, the window including repairs and the full historical session. These commands are read-only. For funds, replace `rt_min` and `stk_mins_1min` with `rt_etf_min` and `etf_mins_1min`.

```bash
finance-mcp tushare_coverage dataset=rt_min_0945 'partition="20261222"' view=raw
finance-mcp tushare_coverage dataset=rt_min_0945 'partition="20261222"' view=combined
finance-mcp tushare_coverage dataset=stk_mins_1min 'partition="20261222"'
```

1. **Align timestamps.** Page through `tushare_read` at a fixed revision. Read live data one slot at a time and historical data by session. Join on the literal `ts_code` and Beijing `trade_time`. Report symbols present on only one side, duplicate keys and missing slots separately. Compare full days only for symbols with all 241 timestamps on both sides. Keep 09:30 separate and start the afternoon at 13:01.
2. **Track cumulative differences.** Let H and R denote historical and live bar volume. For each symbol, accumulate `D(t) = Σ(H − R)` from the open. Record each bar difference and cumulative differences at 11:30 and 15:00. Repeat for turnover. If a difference remains at the close, check missing rows, repairs, units, symbol identity and revisions against the daily record.
3. **Test the adjacent-minute explanation.** If history assigns some trades one bar earlier, the excess at t must fit both the current historical bar and the next live bar. Check `0 ≤ D(t) ≤ min(H(t), R(t+1))` within each trading session, stopping at lunch and the close. All 218,251 observations with unequal cumulative volumes on December 21 and 22 met this volume constraint. Yet treating the cumulative turnover difference as the value of those trades put nine observations outside the amount range implied by the two bars' overlapping prices by more than CNY 100 and 1% of the turnover difference. Volume alone cannot reconstruct the trades.
4. **Choose the response.** When only the intraday allocation differs, preserve both series and calculate affected signals separately. Keep prices and volumes from the same source. Flag turnover exceptions as in T29 before rechecking the original feed and native 5-minute and 15-minute bars. Carry the flag forward even if the longer window passes. When a reliable revision arrives for the same symbol, frequency and timestamp, follow the [replay procedure](storage.md) on a copy, verify it and retain rollback evidence.

**Worked example from T28.** On 2026-12-22, the cumulative difference for `600567.SH` was already 68,000 shares at 09:44. At 09:45 the bar difference was 36,348,800 − 25,464,600 = 10,884,200 shares, bringing the cumulative difference to 10,952,200. It fell to 141,300 at 09:46 and reached zero at 11:30. Counting each bar difference as lost volume would double-count trades.

## Collection order

1. Check the roster at 09:00. On the first run after opening, freeze the Shanghai and Shenzhen listings from `stock_basic` and `etf_basic` separately, including suspended securities. Request `rt_k` and `rt_etf_k` manually.
2. From 09:30 to 11:30 and 13:01 to 15:00, fetch up to 300 symbols per batch and retry missing codes. Publish immediately when complete. At second 57, save available valid rows and report outstanding codes.
3. Starting the next minute, combine gaps per symbol into one `rt_min_daily` or `rt_etf_min_daily` request. A late start recovers earlier windows the same way. Lunch runs repairs only. Reconcile remaining gaps at 15:05. Stocks and ETFs share the [request quota](limits.md). Resume after the last attempted symbol at the next window. Empty responses leave gaps open for the next pass.

The stock roster accepts exactly one `L` and one `UN` for the same code when their identity fields and valid listing dates agree, the date has arrived and neither row carries a delisting date. A lone `UN` never qualifies. The collector writes the directory revision and its decisions to `listing-review.json` beside the frozen roster. `listed_over_unlisted` lists resolved pairs. Other duplicate codes are withheld and reported in `listing_conflicts`. They keep combined coverage and the final check incomplete while other symbols continue. A missing or empty roster still blocks collection.

For ETFs, the pending status is `P`. A single `L` and `P` pair can count as one listing if the exchange matches the code, the fund name and identity fields agree, and the `L` listing date is valid and has arrived. The pending row may omit dates. Any supplied setup and listing dates must match. A delisting date disqualifies the pair. Other duplicate keys stay in `listing_conflicts`. Only the affected symbols are excluded. The same rules apply to classified auction views.

Prices, volume and amount must be finite and nonnegative, with a positive close. Except at 09:30, the open and close must fall within the reported range. Repairs continue each minute from 15:01 through 15:04. The final check at 15:05 reports `complete` if all slots are present. Otherwise the job fails with `incomplete`, the number of missing bars in `remaining` and affected symbols in `missing`. Original and repair files remain available.
