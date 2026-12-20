# 工作区与补缺

[English](../en/workspace.md)

读取为空时，先确认服务指向的工作区，再核对数据集与分区日期。根据下载记录决定是否补采。

默认数据位于启动目录的 `.finance-mcp/resource/`。服务与本地单次命令应使用同一个 `workspace_dir`。

![三个目录分别管理自己的数据和状态](../figure/workspace.svg)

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

## 定位缺失数据

新闻按北京时间收到日期落盘。先查 `news_catalog` 中的 `possible_gap`。只有财联社支持按日期补历史。

行情日线按年保存，分钟和快照按 UTC 日保存。`.observations` 记录每次尝试，`.state` 保存版本与 BTC 校验，`.pending` 记录待补区间。Tushare 单独管理市场分区。

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

下载后再执行第一条命令复查。结束日期不包含在范围内。完整 UTC 日应有 1,440 个不同的分钟时间戳。下图用股票举例，展示为什么总行数相同也会有缺口。

![两只股票行数相同，其中一只存在重复和缺失](../figure/coverage.svg)

[行情检查](klines.md) · [Tushare 分区](tushare/workspace.md)
