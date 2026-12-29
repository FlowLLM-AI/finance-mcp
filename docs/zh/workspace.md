# 工作区与补缺

[English](../en/workspace.md)

读取为空时，先确认服务指向的工作区，再核对数据集与分区日期。根据下载记录决定是否补采。

默认数据位于启动目录的 `.finance-mcp/resource/`。对照服务和本机 `run` 时，同时核对 `workspace.root` 和 `workspace.resource_dir`。同一目录下的两个实例能共享数据，也能使用不同的 `workspace.state_root` 存放进程状态。

![三个目录分别管理自己的数据和状态](../figure/workspace.svg)

| 要找的数据 | 按什么找文件 | 先核对什么 |
| --- | --- | --- |
| [快讯修订](news.md) | 北京时间收到日期 | `received_at` 可能已经是发布日的次日 |
| [BTC 分钟线](klines.md) | UTC 开盘时刻 | 一个北京时间自然日跨两个 UTC 文件 |
| [Tushare 分区](tushare/workspace.md) | 市场、数据集、返回的分区键 | 读取时使用的版本 |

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

在[下载管理](downloads.md)中，按同一个 UTC 日检查缺失的时间戳、补采、再核对。只数行数会漏掉问题。例如下图两只股票的记录数相同，覆盖的时段却不同。

![两只股票行数相同，其中一只存在重复和缺失](../figure/coverage.svg)
