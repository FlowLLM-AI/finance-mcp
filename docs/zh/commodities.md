# 原油、黄金与白银

[English](../en/commodities.md)

能看到黄金现价却查不到昨日日线时，先在 `market_catalog` 核对 `metals_daily.enabled`。油价缺一天时，先看上游当天是否有报价。

先核对报价单位和日期。下面三条命令读取服务工作区中已有的分区。

```sh
finance-mcp market_read dataset=wti_daily symbol=WTI limit=5
finance-mcp market_read dataset=metals_daily symbol=XAU limit=5
finance-mcp market_read dataset=metals_spot symbol=XAG limit=5
```

## WTI 库欣现货

DataHub 提供 EIA 的报价，单位为美元/桶。每天北京时间 08:05 和 20:05 更新。按 `rows` 中的实际报价日分析。`no_observation` 表示当天缺报价，保留空值，遇到真实负油价也要保留。非连续报价没有逐分钟的完整性标准，`complete=null`。

## 快照和日线

XAU 与 XAG 的单位都是美元/金衡盎司。每 5 分钟取一次免密钥快照，按上游报价时间去重。错过的盘中报价无法用日线还原。

先[注册 Gold API](https://gold-api.com/signup)，登录后在 Dashboard → API Keys 创建密钥。获取 UTC 日线 OHLC 时，在服务端设置 `GOLD_API_KEY` 并重启。两种金属与重试共用工作区每小时 10 次历史请求额度。多个工作区共用密钥时，各自计数，合计仍可能超限。`FINANCE_METALS_ENABLED=0` 会同时关闭两类采集。重试前先在 `market_catalog` 查看 `answer.metals_daily.enabled`。

[覆盖与日期](klines.md) · [配置密钥](configuration.md)
