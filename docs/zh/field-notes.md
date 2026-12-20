# 数据使用经验

[English](../en/field-notes.md)

从三个常见问题入手，判断一条记录什么时候可见、一段行情是否完整、两张表能否合并。需要调用命令时查看 [Agent Skill](agents.md)。

## 回测到底能看见哪一版快讯？

一条快讯 10:00 发布，10:03 首次收到，10:09 收到更正。10:05 的回测只能使用第一版。指定带时区的截止时间，再核对 `received_at`。本地没保存当时的版本时，要明确告诉用户历史不足。

![10:05 能看到的版本](../figure/news-history.svg)

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

[快讯修订、漏采与阅读进度](news.md)

## 一天到底要读多少根分钟线？

北京时间的一天跨两个 UTC 文件。还原全天要 1,440 根不同的分钟线，比较相隔 24 小时的两个收盘价要 1,441 个连续收盘点。如果只问昨天涨跌，比较最近两根已收盘的北京时间官方日线。

![北京时间自然日跨两个 UTC 分区](../figure/utc-day.svg)

[分钟线收盘延迟与跨日读取](klines.md)

## 行数对了，怎么还会缺数据？

一分钟重复两次，刚好可以抵消另一个缺失分钟。检查沪深历史分钟线时，逐证券、逐交易日核对时间点。实时窗口要同时看 `expected`、`coverage` 和 `missing`。

![行数相同也可能有缺口](../figure/coverage.svg)

[股票分钟线](tushare/stocks.md) · [实时窗口补缺](tushare/realtime.md) · [回测和跨表核对](tushare/overview.md)

[贡献一条验证过的使用经验](../../CONTRIBUTING_ZH.md)
