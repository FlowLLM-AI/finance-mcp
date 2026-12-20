# 数据避坑 Skill

[English](../en/field-notes.md)

把查询方法和判断数据的经验一起交给 Agent。[内置 Skill](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md) 在 `references/` 下附带三份使用笔记，安装时请保留整个目录。

## 回测到底能看见哪一版快讯？

一条快讯 10:00 发布，10:03 首次收到，10:09 收到更正。10:05 的回测只能使用第一版。指定带时区的截止时间，再核对 `received_at`。本地没保存当时的版本时，要明确告诉用户历史不足。

![10:05 能看到的版本](../figure/news-history.svg)

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

[快讯原始笔记](../../finance_mcp/builtin/skills/finance-mcp/references/news.md) · [保留阅读进度](news.md)

## 一天到底要读多少根分钟线？

北京时间的一天跨两个 UTC 文件。还原全天要 1,440 根不同的分钟线，比较相隔 24 小时的两个收盘价要 1,441 个连续收盘点。如果只问昨天涨跌，比较最近两根已收盘的北京时间官方日线。

![北京时间自然日跨两个 UTC 分区](../figure/utc-day.svg)

[行情原始笔记](../../finance_mcp/builtin/skills/finance-mcp/references/market.md) · [BTC 操作指南](klines.md)

## 行数对了，怎么还会缺数据？

一分钟重复两次，刚好可以抵消另一个缺失分钟。检查沪深历史分钟线时，逐证券、逐交易日核对时间点。实时窗口要同时看 `expected`、`coverage` 和 `missing`。

![行数相同也可能有缺口](../figure/coverage.svg)

[Tushare 原始笔记](../../finance_mcp/builtin/skills/finance-mcp/references/tushare.md) · [实时窗口补缺](tushare/realtime.md)

## 经验和权限分开管理

安装[完整 Skill 目录](../../finance_mcp/builtin/skills/finance-mcp/)保留上述经验。另存一份[按当前权限生成的调用指南](agents.md)，实际调用时仍由服务检查授权。也欢迎[贡献一条验证过的使用经验](../../CONTRIBUTING_ZH.md)。
