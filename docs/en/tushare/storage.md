# Storage and revisions

[中文](../../zh/tushare/storage.md)

Keep the dataset, partition, `revision` and replay cutoff to reproduce a calculation.

Files live under `<workspace.root>/<workspace.resource_dir>/tushare/`. The default resource directory is `resource`. The [catalog](catalog.md) lists all six markets and paths.

| What changed? | First check |
| --- | --- |
| The same query returns a different result | Compare `partition.revision` and [retained versions](#find-a-file) |
| A raw read fails with a conflict | Inspect [duplicate keys](#offline-duplicates) and record any excluded rows |
| A download stopped before publication | Check [recovery](#publication-and-recovery) before retrying the same partition |

## Find a file

| Dataset | Example index |
| --- | --- |
| Reference and daily | `a_stock/stock_basic.json`, `a_stock/2026/20261218/daily.json` |
| Overseas financials | `us/us_fina_indicator/AAPL.json` |
| Historical minutes | `a_etf/2026/20261218/etf_mins_5min.json` |
| Live minutes | `a_stock/realtime/20261218/rt_min/0945.json` |

Hong Kong and US financial files keep the original `ts_code`. The delisted `00013!.HK` and the later `00013.HK` identify different issuers and use separate files, `00013!.HK.json` and `00013.HK.json`. Keep embedded markers in US symbols such as `PVILF!AA` too. Pass the original symbol without the file extension when reading.

Each partition has one JSON index. For daily quotes, `daily.json` stores publication times, full SHA-256 revisions, row counts and quality evidence in `history`. Each digest has one immutable `daily.<revision>.parquet` file. All revisions are retained. An identical refresh updates the observation time. Changes to repair evidence or conflict status create an event. A → B → A produces three events and two files.

`as_of` requires a time zone. Each partition uses its last event at or before that instant. Dates without a publication are omitted. A dataset with no visible partitions raises `FileNotFoundError`. Omit the cutoff for the latest data. Use the actual publication time of a backfill. Its trading date alone cannot establish availability.

```python
from finance_mcp import Market

store = Market("workspace/resource/tushare")
pin = store.snapshot(["daily"], "20261218", "20261218", as_of="2026-12-24T09:30:00+08:00")
print(pin.partitions)
print(pin.table("daily", "20261218", columns=["ts_code", "close"]))
```

## Minute turnover types

The writer stores `amount` in CNY as `Float64` for historical, live and repair minutes for stocks and ETFs. It rejects integers with absolute values above `2**53` before publication to avoid precision loss. `Snapshot.table()`, `tushare_read` and direct Parquet reads use the same stored values. See [T32](../../zh/tushare/pitfalls.md#t32-全零窗口的成交额类型).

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

- `view=classified` reads both daily auction feeds (`stk_auction`, `etf_auction`) and both current rosters (`stock_basic`, `etf_basic`). The view checks listing and available delisting dates, collapses identical quotes and lists disagreements in both `conflict_codes` and `missing`. Codes matching both or neither roster appear in `unclassified`. A roster refresh can change historical classifications. The result includes all four source revisions. A missing auction quote does not imply zero volume.
- `view=unambiguous` applies to daily datasets with declared keys. It omits all rows belonging to conflicting keys before pagination and reports `excluded_rows`. Coverage still returns `complete=false` for a conflicted source.
- `view=consensus` works on full trading-day partitions of `us_daily`, `us_etf_daily`, `us_daily_adj` and `us_adjfactor`. Group by the complete declared key, including exchange for adjustment factors. Pagination follows grouping. A null alongside a value counts as a disagreement. All-null fields stay null. Disputed fields return null and appear in `conflict_fields`. Check `raw_rows`, `collapsed_rows` and `disputed_keys`. Missing keys prevent projection. Conflicted partitions retain `complete=false`.

```sh
finance-mcp tushare_read dataset=etf_auction 'partition="20261221"' view=classified limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' view=unambiguous limit=5
finance-mcp tushare_read dataset=us_etf_daily 'partition="20261217"' view=consensus 'columns=["ts_code","close","conflict_fields"]' limit=5
```

Use the same `dataset`, `partition` and `view` for `tushare_coverage` and omit `limit`. The `classified` check covers only the target roster. Symbols in both rosters are excluded from `expected`. Inspect `unclassified` even when `complete=true`.

## Premarket and price checks

`tushare_coverage` checks the full archives below and returns `partition.quality`. Missing expected rows, fields requiring review or excluded conflicts give `complete=false`. Parameterized symbol queries are outside this check. Raw `tushare_read` keeps its original columns. Use `view=quality` to exclude conflicting keys before pagination and append `quality_flags` to the remaining rows. Flagged rows retain their original values. Use `flagged` for the distinct row count because one row can have several flags.

- `stk_premarket` requires a local `stock_basic` table. Listing intervals determine `expected`, `missing` and `unexpected`. Evidence comes only from published suspension, auction, 09:30 minute and daily feeds. Missing rows with a full suspension and no resumption or trade evidence appear in `quality.suspended`. Check `resumed_missing`, `listing_day_missing` and `traded_missing` for resumptions, new listings and trades. Missing rows remain absent. A missing, nonfinite or nonpositive previous close or price limit flags the corresponding field.
- When the previous close is null, `reference_pre_close` requires equal positive values for the previous trading session's close and the current auction's previous close. Resumptions and first listings are excluded. This uses local data from `trade_cal`, `daily` and `stk_auction`. See `quality.sources` for the revisions. The latest observation time among these three inputs determines reference availability. Pass a timezone-aware `reference_as_of` to hide later reference values. Rosters and original fields still use the current archive, so the result cannot reconstruct a historical snapshot.
- For a null previous close, check `pre_close_context` and `changed_shares`. Categories cover listings, resumptions, a concurrent share change since the previous session and unknowns. Correlation alone cannot establish cause. For missing resumptions, `quality.post_close_references` records a positive previous close only when the auction and daily values agree. Check sources and `reference_observed_at`. The `reference_as_of` cutoff also gates these references and prior share comparisons. Raw gaps, nulls and coverage status remain unchanged.
- `hk_daily`, `hk_daily_adj`, `us_daily`, `us_daily_adj`, `us_etf_daily` and static `index_global` distinguish missing or nonfinite OHLC values (`incomplete_ohlc`), range violations (`outside_range`), positive volume with a zero close (`zero_close`) and missing keys (`missing_key`). Leave a return missing when either price is unusable. Keep intervening rows to avoid bridging sessions.
- A positive raw US close differing from the unique same-day `us_adjfactor.close_price` by more than USD 0.005 gets `cross_table_close`. A separate `reference_close` requires zero closes and matching positive volumes in both quote tables, matching exchanges in the adjusted and factor tables, both factors equal to one and a factor-table close strictly between zero and USD 0.005. Missing evidence or multiple rows per ticker prevent a reference. Keep the raw close and its warning.
- For raw Hong Kong quotes, `close_range_advisory` requires only the close to be outside the range, an open inside a valid range and an exact `hk_adjfactor.close_price` match. Keep `outside_range` visible and count these rows in `quality.advisory`. These advisories alone allow coverage to pass.
- Both checks use published local revisions for the same session. Inspect `quality.sources` for versions and observation times. A timezone-aware `reference_as_of` on `view=quality` hides later references and cross-table flags.

```sh
finance-mcp tushare_coverage dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00
finance-mcp tushare_read dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00 limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261231"' view=quality 'columns=["ts_code","close","quality_flags","reference_close","reference_observed_at"]' limit=5
```

When the full partition changes for these datasets or `us_adjfactor`, `partition.refresh` records the previous revision, keys added and removed, new and resolved conflicts, revisions to unique keys and counts by field. Each category lists up to 20 sample keys. A disappearing conflict counts as removed, never resolved. Identical refreshes retain the last change summary. Check the download's `changed` flag to identify a new change. Initial publications and older archives without comparisons have no summary.

## Fund closing check for 2020-02-25

For [case T34](../../zh/tushare/pitfalls.md#t34-交易日内的基金日线可能少了尾盘), the full `fund_daily` partition supports `view=quality` for the reviewed date only. It uses the daily feed, `etf_mins` and `etf_mins_1min`. It checks all three archived frequencies by original symbol and uses the first same-symbol previous close from February 26–28. Raw data and default reads stay unchanged. A flagged quality view retains incomplete coverage. See `quality.sources` for source revisions.

To replay the four fund additions, compare the daily fields and following previous close with the [closing evidence](../../../finance_mcp/plugins/finance/data/tushare/quality/tails.py). Check native 1, 5, 15, 30 and 60 minute bars by interval end, keeping 09:30 separate. Verify cumulative volume, turnover and closing price at 14:45 and 15:00 for each archived frequency and also at 14:48 for one-minute bars. Both five-minute turnover checkpoints for `166025.SZ` are CNY 0.01 below their one-minute counterparts. Keep the observed values. Append only complete verified symbols missing from the roster. Check `repair.previous_revision`, `repair.codes` and `volume_exceptions`.

```sh
finance-mcp tushare_coverage dataset=fund_daily 'partition="20200225"' view=quality
finance-mcp tushare_read dataset=fund_daily 'partition="20200225"' view=quality limit=1000 'columns=["ts_code","quality_flags","close","reference_close","reference_vol","reference_amount","reference_observed_at"]'
```

- `daily_volume_short` and `daily_close_mismatch` can overlap. The `cutoff_evidence` field indicates a matching 14:48 or 14:49 boundary, a possible split within 14:49, or an unconfirmed cutoff. The earlier matching point takes precedence.
- `reference_close` uses the 15:00 close. Divide one-minute volume by 100 for `reference_vol` in lots and turnover by 1,000 for `reference_amount` in thousands of CNY. Withhold turnover for interval differences above CNY 0.03, daily differences above CNY 0.10, an unconfirmed cutoff or minute turnover flags. These limits apply to this review only. Keep raw daily changes separate from reference prices.
- `next_trade_date` identifies the confirming session. The latest input observation determines `reference_observed_at`. An earlier timezone-aware `reference_as_of` hides findings and references with `quality.withheld=true`. This view cannot reconstruct intraday availability.
- To replay the 15-minute repair, check `repair.intervals.previous_revision` first. Keep 09:30 separate and aggregate within each half day by interval end. Require matching volume across all five frequencies. Use native six-field bars confirmed by both shorter periods only for volume changes. A turnover-only change must not worsen either comparison. Skip securities with turnover warnings. Match the archived cell list to `cells_sha256`, verify old values, apply native values and verify the output digest and volume across all 9,690 bars. Retain the T33 insertion metadata.

## Publication and recovery

Publish the JSON index atomically after writing the validated data. Empty results leave previous data intact. Use the returned partition key for custom queries.

`.state` holds partition locks, checkpoints and gaps. `.pending` tracks failed minute days beyond the two-session window. `.observations` records batch results. Inspect `metadata.failures` before retrying failed partitions.

Manual and scheduled full refreshes use the same publication checks. The collector compares the result with the published partition under its lock.

- Mainland stock and fund daily quotes and stock and ETF rosters must retain all published symbols. US listings are identified by symbol and listing date, so names and delisting dates can change. Overseas financial histories must retain every reporting period.
- US directory versions must share at least one listing. A withdrawn ticker may keep entire rows with an unknown listing date, a valid delisting date or a unique replacement candidate supported by [T37](../../zh/tushare/pitfalls.md#t37-美股目录中的代码消失). Reused tickers and ambiguous dated withdrawals block publication. `symbol_changes` records candidates only.
- US filings can keep distinct valid announcement dates for the same complete report key. A verified [fiscal year revision](../../zh/tushare/pitfalls.md#t38-同一报告期的财年标签整体变化) records the prior revision, period count and shift in `fiscal_year_revision` and preserves the predecessor under `.state/us_fina_indicator/<symbol>/repairs/`. If the notice also changed, compare the old and new dates in `fiscal_year_revision.notice_revision`. Missing periods, missing columns and empty responses for published histories block publication.
- `retained_keys` identifies rows carried forward from an earlier version. The partition timestamp does not indicate when those rows were last confirmed. Their presence makes `tushare_coverage` return `complete=false`. A complete provider response clears the marker.
- Check each mainland, fund, Hong Kong and US adjustment factor table against its own previous version for the session. Include the exchange for US factors. Factor and price tables can cover different symbols, as shown in [T17](../../zh/tushare/pitfalls.md#t17-复权因子多于当日报价).
- Mainland stock and fund daily prices require a finite value in each of the open, high, low and close columns. Each factor table requires a finite factor. Individual nulls are allowed. Missing or entirely unusable columns block publication and fail coverage checks on older files.
- Historical minutes check the published symbols independently for each session and frequency. Only code substitutions verified against that session are allowed. A shortened daily roster cannot shrink an existing minute partition.
- First publications require independent coverage checks. For overseas financials, passing only `ts_code` refreshes the entire history of that security. Other parameterized queries write to separate partitions.

An interruption before the index commit leaves readers on the last publication. A retry verifies any existing file before reuse and stops on a checksum mismatch.

Convert an existing archive with the [standalone script](../../../scripts/migrate_tushare.py) in the checkout. Use a separate empty destination and keep receipts outside both roots. Pause writers for the final index and verification. Switch readers, writers and data together. Keep the original directory for rollback.

```bash
python scripts/migrate_tushare.py copy source staging receipts.jsonl
python scripts/migrate_tushare.py index source staging receipts.jsonl
python scripts/migrate_tushare.py verify source staging receipts.jsonl
```

For pre-repair backups, pass the same repeatable `--backup <directory>` to `index` and `verify`. The script matches each `<dataset>/<partition>/info.json` to the digest of `original.parquet` when present. Migration uses successful completion times, falling back to recorded observation times when logs are absent. Files without timing evidence are `unverified` and accessible only by known digest. An event with missing bytes is `unavailable`. A cutoff in that interval raises an error.

`revision` identifies the file content and `origin` records its source. A `repair` object holds evidence such as `previous_revision`, `commit`, `codes`, `reconciliation` and `intervals`. A source label alone never triggers repair archival.

On identical values and types, a refreshed repair keeps its original bytes and evidence and recomputes coverage. Later publications preserve the repair evidence in the historical event.

Historical minute retries reuse checkpoints across runs for the same date, frequency, symbol batch and dependency revisions. Retries revalidate timestamps and applicable volume totals, then fetch damaged batches again. If a daily partition or ETF roster changes before publication, the download fails and the previous minute partition stays in place. A successful publication clears partial batches for that date and frequency.

For full-day stock and ETF minutes, `tushare_coverage` rebuilds the roster from the daily data and historical listing rules. It verifies each expected timestamp, prices, sizes and applicable volume totals. Missing roster inputs prevent a complete result even when the checksum matches. `missing` includes absent or invalid symbols and `unexpected` lists symbols outside the roster. This read-only check excludes custom queries for individual symbols.

For the seven sessions in [case T21](../../zh/tushare/pitfalls.md#t21-上海部分-15-分钟线的成交量放大约-100-倍), 15-minute partitions also report `shanghai_volume_check`. Its `symbols` counts checked symbols. The `source` and `revision` identify the daily reference. Coverage is read-only. Save a copy of any historical minute revision you need before downloading again.

## Downloading and reproducing historical minutes

The downloader requests `stk_mins` for stocks and `etf_mins` for ETFs, using the actual symbol, Beijing time and separate `freq=1min`, `5min` and `15min` requests. For full sessions, `*_mins_1min` requests one-minute bars. A regular `*_mins` job requests both five- and fifteen-minute bars. For a single frequency, query the client in isolation. The provider can revise historical responses.

### Replaying a transformation from its inputs

1. **Keep the inputs.** Identify each bar by market, trading date, frequency, original symbol and interval end. Save the endpoint, parameters, fields, observation time, response and SHA-256. Retain the original Parquet and the partition index, daily and ETF roster revisions, code commit and writer versions. Record the earliest verifiable source. A digest alone cannot recover the values.
2. **Rebuild the roster.** Report literal daily symbols separately from the [historical rules](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py). Start with Shanghai and Shenzhen stocks or the intersection of fund daily rows and the ETF list. Check effective dates, share classes and suffix variants. Request the symbol that actually traded. Preserve existing rows and list added and removed keys separately. A documented exception replaced displaced `601607.SH` rows with native `600849.SH` rows in specific partitions before 2010-03-05. Limit this to verified cases and avoid global renaming.
3. **Compare intervals.** Require exactly 241, 49 and 17 unique timestamps per symbol. Keep 09:30 separate. Group by interval end starting at 09:31 and 13:01. Multiply daily lots by 100 for shares or units. Check daily totals, each five- and fifteen-minute interval, prices and turnover separately. A difference above both 50 units and 1% of daily volume is a screening signal only. Use shorter intervals as corroboration and retain native observations.
4. **Replay field changes.** On a copy, restore roster additions before applying field corrections. [T21](../../zh/tushare/pitfalls.md#t21-上海部分-15-分钟线的成交量放大约-100-倍) changed only verified fifteen-minute `vol` values. Sort by `ts_code, trade_time` and export those columns plus Float64 `vol` with the Polars CSV defaults, including the header. Compare the SHA-256 of the UTF-8 bytes with the same projection of the original native fifteen-minute response. Both finer frequencies must agree interval by interval and match the daily total. Keep prices, turnover, zero-volume bars and other symbols unchanged. Never divide the whole series by 100.
5. **Verify the result.** Log input and output revisions, added and removed keys, old and new values by field, evidence and backup locations at every step. Chain each input to the previous output. Check unaffected values, the grid and coverage. Compare revised downloads separately. To reproduce an earlier result, use the archived inputs and verified changes. Identify missing inputs that prevent exact reconstruction.

For example, on 2015-06-17 the one- and five-minute records for `000001.SZ` both totaled 171,594,225 shares. They disagreed in 44 five-minute intervals. A daily total check alone would miss this. Regular downloads do not automatically replay historical repairs.

### Replaying the native 15-minute revision of 2026-12-23

- Find the backed-up file matching `repair.previous_revision`. Repeat the original query and compare each value with the saved response by literal symbol and time. Report any upstream revisions separately and use the saved input for replay.
- Keep 09:30 separate. For each later interval, check the first open, maximum high, minimum low and last close across positive-volume subintervals. Use all subintervals if none traded. The 1-minute and 5-minute inputs must each reproduce native 15-minute prices, volume and turnover. Check daily OHLC, the 15:00 close, daily volume and [the T25 turnover criteria](../../zh/tushare/pitfalls.md#t25-三种分钟线成交额相同仍可能与日线有差). Hold any case that loses a previously recorded trade.
- Update only approved existing keys. Take `open, high, low, close, vol, amount` from the same native 15-minute response. Preserve row order, types and all other values. Use precision checks only for selection. Store the actual native amounts without rounding or balancing.
- For this batch, compute `repair.reconciliation.native_sha256` per partition. Include all 17 bars for each approved symbol as arrays of the literal code, timestamp string and six floating-point values in the order above. Sort by code and time and hash the bytes from Python's `json.dumps(rows, separators=(",", ":")).encode()` with SHA-256. Check `batch_sha256`, field counts and the output revision separately. Rerun coverage and report literal daily symbol differences separately.

### Replaying the 15:45 interval and closing corrections

The full six-field comparison above applies to the earlier batches that day. For the 36 symbol-days in [T30](../../zh/tushare/pitfalls.md#t30-记录齐全成交却集中到了午后) and [T31](../../zh/tushare/pitfalls.md#t31-收盘量漏记与收盘金额多记要分开查), check each partition's `repair.reconciliation.scope` and replay the saved cell list.

| scope | Date | Permitted changes |
| --- | --- | --- |
| `closing_volume_amount` | 2009-07-02 | One stock, `vol` and `amount` at 15:00 |
| `closing_amount_only` | 2013-11-07 | Eight stocks and one ETF, `amount` at 15:00 |
| `confirmed_intervals` | 2017-03-30 | 26 stocks, 562 changed values in 241 bars, excluding intervals with shorter-bar turnover flags |

1. Start with the original backed-up partition and metadata. Check daily records and native 1-, 5-, 15-, 30- and 60-minute responses by symbol. Reconcile volume and turnover from 1 to 5, 1 to 15, 5 to 15, 15 to 30 and 15 to 60 minutes. The 2009 one-minute evidence came from a separate query. The 2013 one- and five-minute stock bars also had staging copies. Neither check published new shorter intervals.
2. Check each old value before taking the same field from the native 15-minute bar for that symbol and end time. For 2013, require unchanged closing volume and OHLC, unchanged volume and turnover elsewhere and exact daily totals after the edit. For 2017, also check aggregated prices, daily OHLC, volume and whole-yuan turnover. Comparing whole yuan is specific to this sample. Retain the original cents.
3. Use the array encoding above to compute `native_sha256` over the provider's 15-minute rows and `selected_sha256` over the rows actually retained for those symbols. The hashes can differ for 2013 because other intervals kept their old prices. The full comparison should find 573 changed values across 251 bars. The writer used pandas 3.0.6 and PyArrow 25.0.1. A different writer version can change file hashes.
