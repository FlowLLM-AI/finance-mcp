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
| Live minutes | `a_stock/realtime/20261218/rt_min/0945.parquet` | Separate windows for snapshots, original bars and repairs |

Older live files under `snapshot/1min`, `feed/1min` and `repair/1min` remain readable when their checksum matches the requested revision. New writes use the API paths in the [workspace layout](workspace.md).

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

## Publication and recovery

Validated files are replaced atomically. Unchanged data creates no revision. Empty results leave good data intact. Use the returned partition for custom queries. Import snapshots with `from finance_mcp import Market, Snapshot`. The old import path was removed. Pins expire with retained files. Archive copies for long-term reproduction.

`.state` holds hashes, checkpoints and gaps. `.pending` tracks failed minute days beyond the two-session window. `.observations` records batch results. Inspect `metadata.failures` before retrying failed partitions. Previous workspaces are not migrated automatically. Recollect into a fresh resource directory.
