# Workspace and recovery

[中文](../zh/workspace.md)

If a read returns no rows, check the service workspace, then the dataset and partition date. Use download records to decide whether to retry.

The default archive is `.finance-mcp/resource/` under the launch directory. Match both `workspace.root` and `workspace.resource_dir` when comparing a service with a local `run`. Two instances can share resources while placing process state in separate `workspace.state_root` paths.

![Three independent storage trees](../figure/workspace.svg)

| Looking for | Choose the file by | Check first |
| --- | --- | --- |
| A [news revision](news.md) | Shanghai receipt date | `received_at` can fall on the day after publication |
| A [BTC minute](klines.md) | UTC open time | A Shanghai day spans two UTC files |
| A [Tushare partition](tushare/workspace.md) | Market, dataset and returned key | Confirm the revision used for the read |

```text
<workspace>/resource/
├── news/
│   ├── <source>/YYYY/YYYYMMDD.jsonl
│   ├── .state/<source>/
│   └── .observations/
├── market/
│   ├── <dataset>/<symbol>/YYYY.parquet
│   ├── <dataset>/<symbol>/YYYY/YYYYMMDD.parquet
│   ├── .state/
│   ├── .pending/
│   └── .observations/
└── tushare/
```

## Locate missing data

News files follow receipt dates in Shanghai. Check `possible_gap` in `news_catalog` before relying on an uninterrupted history. Only CLS accepts historical ranges.

Markets store daily series by year and minutes or snapshots by UTC date. Check `.observations` for attempts, `.state` for revisions and BTC checks, and `.pending` for retry ranges. Tushare maintains separate market partitions.

Use the [download guide](downloads.md) to check missing timestamps, repair the affected UTC day and verify it again. Counts alone can hide gaps. These two stocks have the same number of rows but different coverage.

![Two stocks with equal counts and different coverage](../figure/coverage.svg)
