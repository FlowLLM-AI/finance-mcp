# 原油、黄金与白银

[English](../en/commodities.md)

能看到黄金现价却查不到昨日日线时，先在 `market_catalog` 核对 `metals_daily.enabled`。油价缺一天时，先看上游当天是否有报价。

下面的命令只查询存档。省略日期范围时，只查最近有记录的那天。`limit=5` 是行数上限。要对照多个报价日，像第一条命令一样明确给出时间范围。`enabled=false` 会阻止新下载，已有文件仍可读。

```sh
finance-mcp market_read dataset=wti_daily symbol=WTI start=2026-12-04 end=2026-12-09 limit=5
finance-mcp market_read dataset=metals_daily symbol=XAU limit=5
finance-mcp market_read dataset=metals_spot symbol=XAG limit=5
```

## WTI 库欣现货

DataHub 提供 EIA 的报价，单位为美元/桶。每天北京时间 08:05 和 20:05 更新。按 `rows` 中的实际报价日分析。`no_observation` 表示当天缺报价，保留空值，遇到真实负油价也要保留。非连续报价没有逐分钟的完整性标准，`complete=null`。

**判断是否漏采**　依次比较 [EIA 库欣现货](https://www.eia.gov/dnav/pet/hist/RWTCD.htm)、[DataHub 日表](https://datahub.io/core/oil-prices/_r/-/data/wti-daily.csv) 和本地库的最新有效报价日与价格。可以用 [FRED 同序列](https://fred.stlouisfed.org/series/DCOILWTICO) 交叉核对。报价日、发布日和本地抓取时间应分别记录。

- 三者一致时，展示实际报价日，按发布日历等待更新。不要用旧价填满后续日期。
- EIA 已更新而 DataHub 未更新时，标记中转延迟。不要混入期货结算价。
- DataHub 有新报价而下一次成功采集后本地仍落后时，检查请求、日期解析和归档，再补抓对应日期。同日价格不一致时保留版本，单独核对修订。

## 快照和日线

XAU 与 XAG 的单位都是美元/金衡盎司。每 5 分钟取一次免密钥快照，按上游报价时间去重。错过的盘中报价无法用日线还原。

先[注册 Gold API](https://gold-api.com/signup)，登录后在 Dashboard → API Keys 创建密钥。获取 UTC 日线 OHLC 时，在服务端设置 `GOLD_API_KEY` ，再停止并重新启动服务以加载新值。在 `market_catalog` 查看 `metals_daily.enabled`，再确认实际下载结果。设置 `FINANCE_METALS_ENABLED=0` 可同时关闭两类采集。

## 历史请求触发限流时

黄金和白银在同一个工作区共享滚动 60 分钟上限。每次发出历史请求前先预留一次，网络失败和重试也会计数。启动补采时每个标的最多取 5 天。第 11 次会在本机返回 `gold_hourly_limit`，缺口留待后续补采。快照不占历史额度。其他工作区或应用共用同一个密钥时，请合并计算。计数保存在 `resource/market/.state/metals_daily/requests.json`。

[配置密钥](configuration.md)
