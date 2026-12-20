# Workspace and recovery

[中文](../zh/workspace.md)

If a read returns no rows, check the service workspace, then the dataset and partition date. Use download records to decide whether to retry.

By default the service writes below `.finance-mcp/resource/` in the launch directory. Set `workspace_dir` consistently for the service and local commands.

![Three independent storage trees](../figure/workspace.svg)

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

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

Recheck coverage after the download. The end date is exclusive. Verify 1,440 unique minute timestamps per full UTC day. The following stock example shows why a row count alone can hide gaps.

![Two stocks with equal counts and different coverage](../figure/coverage.svg)

[Market checks](klines.md) · [Tushare partitions](tushare/workspace.md)
