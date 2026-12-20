# Storage and revisions

[中文](../../zh/tushare/storage.md)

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

## Publication and recovery

Validated files are replaced atomically. Unchanged data creates no revision. Empty results leave good data intact. Use the returned partition for custom queries. Import snapshots with `from finance_mcp import Market, Snapshot`. The old import path was removed. Pins expire with retained files. Archive copies for long-term reproduction.

`.state` holds hashes, checkpoints and gaps. `.pending` tracks failed minute days beyond the two-session window. `.observations` records batch results. Inspect `metadata.failures` before retrying failed partitions. Previous workspaces are not migrated automatically. Recollect into a fresh resource directory.
