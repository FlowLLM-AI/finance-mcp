# BTC 行情与覆盖检查

[English](../en/klines.md)

昨天收盘看 `binance_daily`，今天盘中看 `market_realtime`，排查缺口看 `binance_1min`。原油与贵金属另见[商品报价](commodities.md)。

先在已运行的服务上读取存档。`market_catalog` 给出标的、单位、主键、时区和启用状态。

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
```

分钟线的 `days=1` 从最近一个已收盘分钟的结束时刻向前取 24 小时。它可能跨两个 UTC 日。要核对完整自然日，使用[含起日、不含结束日的日期区间](downloads.md)。显式指定的区间若完全落在尚未收盘的时段，结果带有 `status: "not_closed"`。

![UTC 自然日和滚动 24 小时的起点不同](../figure/minute-window.svg)

需要联网获取数据时，将[运维配置](../examples/operations.yaml)保存为 `operations.yaml`，只保留 `market_download` 和 `market_realtime`。在服务启动目录使用同一个工作区。指定 `symbols` 时只选一个数据集。

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min","binance_daily"]'
finance-mcp run config=operations.yaml market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

## BTC 三种时间范围

- `binance_daily` 独立下载官方北京时间日线。只保存已收盘日线，首次取最近七天。00:05 更新，08:05 和 20:05 重试待补区间。昨日涨跌比较最后两根日线的收盘价。
- `market_realtime` 返回北京时间今天的日线，`closed=false`。盘中涨跌比较现价和今日开盘价，不写入历史文件。
- `binance_1min` 首次取 24 小时，每分钟重叠 5 根。08:10 检查昨日 UTC 分区和缺口，分钟齐全时核对昨日北京时间日线。

![北京时间一天跨两个 UTC 文件](../figure/utc-day.svg)

以北京时间 12 月 19 日为例，取 UTC 12 月 18 日 16:00 起的 480 根和 19 日 16:00 前的 960 根。分别核对开盘时间是否唯一，缺哪一段就[补对应的 UTC 日](downloads.md)。

## 最新一分钟为什么看起来偏早？

[币安 K 线](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)用 `open_time` 标记开盘时间。北京时间 15:57:30 查询时，15:57 这一根还没收盘，最新已收盘的一根标记为 15:56。计算落盘延迟时，用首次写入时间减去 `open_time + 1 分钟`。

以下是两次 BTCUSDT 本地观察，时间均为北京时间。网络和写盘耗时会变化，这两个样本无法保证延迟上限。

| 开盘 | 收盘 | 首次写入 | 收盘后延迟 |
| --- | --- | --- | ---: |
| 15:55:00 | 15:56:00 | 15:56:05.23 | 5.23 秒 |
| 15:56:00 | 15:57:00 | 15:57:00.62 | 0.62 秒 |

日文件会反复改写，文件修改时间无法还原每根线的首次写入时间。每轮重读 5 根已保存的线时，返回 6 根可能只新增 1 根。核对下载结果中的 `rows` 和 `inserted`。北京时间 08:00 切换 UTC 日文件。

比较相隔 24 小时的两个分钟收盘价时，要把两端一起取到，需要 1,441 个连续收盘点。多次请求时记录每页的 `versions`。

## 存储和查询

在 `resource/market/<dataset>/<symbol>/` 下，日线按 `YYYY.parquet` 保存，分钟和快照按 `YYYY/YYYYMMDD.parquet` 保存。`.state/` 保存摘要和修订，`.pending/` 合并待补区间，`.observations/` 记录每次结果。日线修订后按年保留最多 6 份旧版文件。记录 `versions` 中的修订信息，便于核对计算时使用的文件。

读取和检查默认取最近有数据的一天。`start` 包含、`end` 排除。读取按时间升序，价格用十进制字符串。`offset` 从 0 开始，`limit` 默认 2,000，最大 10,000。校验按日返回行数、缺口和摘要状态，非连续报价的完整性为 `null`。

[任务参考](tools.md) · [定时配置](configuration.md)
