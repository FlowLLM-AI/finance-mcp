# Storage and revisions

[中文](../../zh/tushare/storage.md)

To reproduce a calculation, record the dataset, partition and `revision`. Confirm that exact version is still retained before comparing results.

Files live under `<workspace_dir>/<resource_dir>/tushare/`. The default resource directory is `resource`. The [catalog](catalog.md) lists all six markets and paths.

[Workspace layout](workspace.md) · [Live minutes and repair](realtime.md)

## Find a file

| Dataset | Example | Retention |
| --- | --- | --- |
| Reference and daily | `a_stock/stock_basic.parquet`, `a_stock/2026/20261218/daily.parquet` | Current and six previous distinct revisions |
| Overseas financials | `us/us_fina_indicator/AAPL.parquet` | One per symbol |
| Historical minutes | `a_etf/2026/20261218/etf_mins_5min.parquet` | One per day and frequency |
| Live minutes | `a_stock/realtime/20261218/rt_min/0945.parquet` | Separate windows for original bars and repairs |

Hong Kong and US financial files keep the original `ts_code`. The delisted `00013!.HK` and the later `00013.HK` identify different issuers and use separate files, `00013!.HK.parquet` and `00013.HK.parquet`. Keep embedded markers in US symbols such as `PVILF!AA` too. Pass the original symbol without the file extension when reading.

## Offline duplicates

Ordinary offline tables collapse identical rows. Dedicated tables also compare rows with the same declared key. A sparse row is removed only if another source row contains every known value plus at least one more. Values from different rows are never combined. General APIs have no declared key and only collapse exact duplicates. Historical minutes and live capture retain their own strict checks.

When a key still has multiple rows, the same Parquet file holds all remaining source rows. Stable ordering avoids a new revision when the provider only changes row order. Existing partition metadata and observation logs hold the summary. A pagination failure still leaves the previous revision intact.

| Download result and partition metadata | Meaning |
| --- | --- |
| `duplicates_removed` | Count of identical and fully covered rows removed |
| `status=conflicted` | Source rows saved with unresolved duplicate keys |
| `conflict_keys` | Total number of affected keys |
| `conflict_codes` | Up to 20 distinct tickers, empty without a ticker field |

For conflicted partitions, `tushare_coverage` reports `complete=false`. Both `tushare_read` and `Market.snapshot()` refuse the partition by default. Explicitly opt in for inspection. In Python use `Market.snapshot(..., allow_conflicts=True)`. Direct Parquet access bypasses these checks, so inspect the metadata before computing aggregates.

```bash
finance-mcp tushare_coverage dataset=us_daily 'partition="20261217"'
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' allow_conflicts=true limit=5
```

## Auction classification and conflict filtering

`tushare_read` and `tushare_coverage` default to raw partitions. Both views below run at read time and leave source records intact.

- `view=classified` requires access to both daily auction feeds (`stk_auction`, `etf_auction`) and both current rosters (`stock_basic`, `etf_basic`). The view checks listing and available delisting dates, collapses identical quotes and lists disagreements in both `conflict_codes` and `missing`. Codes matching both or neither roster appear in `unclassified`. A roster refresh can change historical classifications. The result includes all four source revisions. A missing auction quote does not imply zero volume.
- `view=unambiguous` applies to daily datasets with declared keys. It omits all rows belonging to conflicting keys before pagination and reports `excluded_rows`. Coverage still returns `complete=false` for a conflicted source.

```sh
finance-mcp tushare_read dataset=etf_auction 'partition="20261221"' view=classified limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' view=unambiguous limit=5
```

Use the same `dataset`, `partition` and `view` for `tushare_coverage` and omit `limit`. The `classified` check covers only the target roster. Symbols in both rosters are excluded from `expected`. Inspect `unclassified` even when `complete=true`.

## Premarket and price checks

`tushare_coverage` checks the full archives below and returns `partition.quality`. Missing expected rows, flagged fields or excluded conflicts give `complete=false`. Parameterized symbol queries are outside this check. Raw `tushare_read` keeps its original columns. Use `view=quality` to exclude conflicting keys before pagination and append `quality_flags` to the remaining rows. Flagged rows retain their original values. Use `flagged` for the distinct row count because one row can have several flags.

- `stk_premarket` requires access to `stock_basic`. Listing intervals determine `expected`, `missing` and `unexpected`. Evidence comes only from published, authorized suspension, auction, 09:30 minute and daily feeds. Missing rows with a full suspension and no resumption or trade evidence appear in `quality.suspended`. Check `resumed_missing`, `listing_day_missing` and `traded_missing` for resumptions, new listings and trades. Missing rows remain absent. A missing, nonfinite or nonpositive previous close or price limit flags the corresponding field.
- When the previous close is null, `reference_pre_close` requires equal positive values for the previous trading session's close and the current auction's previous close. Resumptions and first listings are excluded. This requires authorized data from `trade_cal`, `daily` and `stk_auction`. See `quality.sources` for the revisions. The latest observation time among these three inputs determines reference availability. Pass a timezone-aware `reference_as_of` to hide later reference values. This cutoff applies only to the reference. Rosters and other fields still use the current archive, so the result cannot reconstruct a historical snapshot.
- `hk_daily`, `hk_daily_adj`, `us_daily`, `us_daily_adj`, `us_etf_daily` and static `index_global` distinguish missing or nonfinite OHLC values (`incomplete_ohlc`), range violations (`outside_range`), positive volume with a zero close (`zero_close`) and missing keys (`missing_key`). Leave a return missing when either price is unusable. Keep intervening rows to avoid bridging sessions.

```sh
finance-mcp tushare_coverage dataset=stk_premarket 'partition="20261223"'
finance-mcp tushare_read dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00 limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261221"' view=quality 'columns=["ts_code","close","quality_flags"]' limit=5
```

When the full partition changes for these datasets or `us_adjfactor`, `partition.refresh` records the previous revision, keys added and removed, new and resolved conflicts, revisions to unique keys and counts by field. Each category lists up to 20 sample keys. A disappearing conflict counts as removed, never resolved. Identical refreshes retain the last change summary. Check the download's `changed` flag to identify a new change. Initial publications and older archives without comparisons have no summary.

## Publication and recovery

Validated files are replaced atomically. Unchanged data creates no revision. Empty results leave good data intact. Use the returned partition for custom queries. Import snapshots with `from finance_mcp import Market, Snapshot`. Pins expire with retained files. Archive copies for long-term reproduction.

`.state` holds hashes, checkpoints and gaps. `.pending` tracks failed minute days beyond the two-session window. `.observations` records batch results. Inspect `metadata.failures` before retrying failed partitions.

Historical minute retries reuse checkpoints across runs for the same date, frequency, symbol batch and dependency revisions. Retries revalidate the grid and applicable volume totals. Publication clears partial batches for that date and frequency.

For full-day stock and ETF minutes, `tushare_coverage` rebuilds the roster from the daily data and historical listing rules. It verifies each expected timestamp, prices, sizes and applicable volume totals. Missing roster inputs prevent a complete result even when the checksum matches. `missing` includes absent or invalid symbols and `unexpected` lists symbols outside the roster. This read-only check excludes custom queries for individual symbols.

For the seven sessions in [case T21](pitfalls.md), 15-minute partitions also report `shanghai_volume_check`. Its `symbols` counts checked symbols. The `source` and `revision` identify the daily reference. Coverage is read-only. Save a copy of any historical minute revision you need before downloading again.
