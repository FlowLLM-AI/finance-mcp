# 实时分钟与补缺

[English](../../en/tushare/realtime.md)

**分钟收齐和证券成交是两个问题。** 一只股票 09:30 成交量为零，09:32 才开始成交。它在 09:30 有一条有效记录，到 09:32 才进入已成交名单。

## 查看一个交易日

```bash
finance-mcp tushare_coverage dataset=rt_min_0930 'partition="20261221"' view=combined
finance-mcp tushare_read dataset=rt_min_0930 'partition="20261221"' view=combined limit=5
finance-mcp tushare_read dataset=rt_min_1030 'partition="20261221"' view=traded limit=5
```

ETF 将 `rt_min` 换成 `rt_etf_min`。两种查询都支持下列 `view` 参数。仅 `tushare_read` 支持 `offset` 和 `limit` 分页。

| view | 返回内容 | `complete` 的判断范围 |
| --- | --- | --- |
| `raw`（默认） | [原始窗口](workspace.md) | 指定分钟的原始数据 |
| `combined` | 原始记录优先，补采只填同一证券、同一行情分钟的缺口 | 合并后的指定分钟 |
| `traded` | 从开盘到指定分钟至少一次 `vol > 0` 的代码和首次观察到成交的分钟 `first_slot` | 从 09:30 到指定分钟的所有应采记录，包含零成交 |

后两种视图需要分钟和补采接口的读取权限。查询时合并已发布文件，包含后来补回的早前行情。用 `tushare_coverage` 查看 `complete`。分区信息中的 `expected`、`received` 按证券与分钟计数，`missing` 列出仍缺记录的代码，`rows` 是分页前的结果行数。有缺口时，已成交名单可能不全，首次成交时间也可能偏晚。

`combined` 和 `traded` 都依赖当天固定的证券名单 `.state/<接口名>/YYYYMMDD/universe.json`，接口名为 `rt_min` 或 `rt_etf_min`。名单缺失或为空时，校验返回 `complete=false`、`partition=null`，读取返回 `not_found`。仍可用 `raw` 查看已发布的原始窗口。

**回测提醒**　10:05 之后补到的早盘记录也会出现在 `combined` 和 `traded` 中。`first_slot` 表示行情分钟，不能证明当时已经收到该记录。

## 采集顺序

1. 09:00 预检。开盘后首次执行时，按 `stock_basic` 和 `etf_basic` 分别固定当日沪深已上市名单，包括停牌证券。`rt_k` 和 `rt_etf_k` 只保留主动查询。
2. 09:30–11:30、13:01–15:00 每批最多 300 只，重试缺失代码。收齐立即发布。到第 57 秒仍有缺口就保存收到的有效行，并记录缺失代码。
3. 从下一分钟开始，把同一证券的多个缺口合并为一次 `rt_min_daily` 或 `rt_etf_min_daily` 查询。中途启动按相同规则补齐早前窗口。午休只补缺，15:05 核对剩余缺口。股票和 ETF 共用[请求额度](limits.md)。

每条分钟记录的价格、成交量和成交额都必须有限且非负，收盘价必须为正。除 09:30 外，开盘价和收盘价必须落在最低价与最高价之间。15:01 至 15:04 继续按分钟补缺。15:05 最后核对，齐全时返回 `complete`。还有缺口则返回 `incomplete` 并标记任务失败，`remaining` 是缺失记录数，`missing` 列出涉及的证券。原始采集和补采文件都保留。
