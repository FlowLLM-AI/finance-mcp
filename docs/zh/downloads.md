# 下载管理

[English](../en/downloads.md)

目录列出有定义的接口。下载之前，先检查本地有没有数据，再确认上游账号是否有权补采。

## 选择采集方式

| 数据 | 定时任务做什么 | 遇到缺口怎么办 |
| --- | --- | --- |
| [快讯与日历](news.md) | 轮询 7 个新闻源，更新 2 份日历 | 财联社可以按日期补采，其他来源只能保留实际收到的列表 |
| [BTC](klines.md) | 分别取分钟线和官方日线 | 查缺失分钟，按范围补采，再次核对 |
| [商品](commodities.md) | 保存实际报价和每 5 分钟采样的快照 | 对照实际报价日，未采到的盘中快照无法还原 |
| [Tushare](tushare/overview.md) | 13 个任务覆盖 53 项定时数据集 | 依次核对交易日、依赖表、账号额度和失败批次 |

服务启动前先检查[默认开启的 19 个定时任务](configuration.md)，联网采集可能消耗账号额度。Tushare 还有两个仅主动查询的专用接口 `rt_k`、`rt_etf_k`，另有 231 项通用接口按参数请求。

## 以补齐一天 BTC 分钟线为例

在服务已启动的情况下检查一个 UTC 日。范围包含起日，排除结束日。`days=1` 查询[滚动窗口](klines.md)，可能跨日。

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

查看 `days` 和 `complete`，完整 UTC 日有 1,440 个互不重复的已收盘分钟。若有缺口，保存 [operations.yaml](../examples/operations.yaml)，只开放 `market_download`。在服务启动目录执行以下本地命令，使用同一工作区联网补采。

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

再次运行第一条检查命令。`rows` 包含重叠的记录，`inserted` 才是新增行数。北京时间 08:10 还会按北京时间的昨日范围核对官方日线。

![找出 12:03 的缺口，重试对应 UTC 日，再确认 1,440 个不同的分钟](../figure/readme-repair.svg)

复查仍有缺口时，先核对日期、交易对和[工作区](workspace.md)。`run` 写入执行命令的机器，远程查询读取服务所在机器的文件。两边指向不同目录时，重复下载也看不到变化。

## 读懂缺口证据

上图中，[覆盖检查](../../finance_mcp/plugins/finance/data/market/coverage.py)按左闭右开区间报告缺口。下面是 `days` 中一天的模拟结果节选。

```json
{
  "day": "2026-12-15",
  "status": "missing",
  "expected": 1440,
  "rows": 1439,
  "duplicates": 0,
  "missing": [["2026-12-15T12:03:00+00:00", "2026-12-15T12:04:00+00:00"]]
}
```

这个区间只缺一个开盘时刻。补采后在同一天核对 `status=complete`、`duplicates=0` 和 `missing=[]`。遇到 `status=damaged` 要先检查文件和元数据。仅凭行数无法确认文件完整。

## 批次失败后怎样处理

1. 需要完整结果时，下载前给命令加 `--json`。重试前查看 `metadata.failures` 和 `metadata.completed`。核实[交易时间](tushare/schedule.md)和[限流](tushare/limits.md)，避免盲目重试。
2. 检查[工作区](workspace.md)。Tushare 历史分钟线可复用已完成的小批次，实时窗口部分发布后还要查看缺失证券。
3. 记录请求参数和 `revision`。[Tushare 分区校验](tushare/storage.md)检查文件与摘要是否一致。证券和时间点是否齐全需要单独核实。

[避坑经验](field-notes.md)
