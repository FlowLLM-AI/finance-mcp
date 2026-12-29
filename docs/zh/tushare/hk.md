# 港股

[English](../../en/tushare/hk.md)

A 股开市不代表港股也开市。遇到 `hk_daily` 缺一天，先查 `hk_tradecal` 和证券上市状态，再决定是否补采。

## 如何判断是否漏采

开市日先把 `hk_basic` 的上市区间与 `hk_daily` 的代码对齐。仅凭 `hk_daily_adj` 中出现该代码，无法判断原始行情是否漏采。再查[日表计划](schedule.md)和下方的日历抽查（[T20](pitfalls.md#t20-市场日历和名单分页)）。

名单和日历每天 06:25、07:25、08:25 及 09:15 更新，A 股休市日末批推迟至 09:25。保留上市、退市和暂停上市名单。按 `hk_tradecal` 在交易日 17:00–22:00 逐小时回查最近 7 个交易日。

每天 22:00 批次末尾按名单和已有财务文件的证券并集，逐只重拉 20100101 至当天的财务历史。空表或历史报告缺失时保留原文件。成功换版后，上一版保留在[分区状态目录](storage.md)。

## 校验已有文件

在[已开放查询的服务](overview.md)上执行，按本地存档替换日期。先核对港股日历分区，再查同一天的日线。财务分区用原始代码。下方用单引号保留 `!`，避免退市前后的公司混在一起。

```sh
finance-mcp tushare_coverage dataset=hk_tradecal
finance-mcp tushare_coverage dataset=hk_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=hk_fina_indicator 'partition="00013!.HK"'
```

## 数据集

| 编号 | API | 用途和条件 |
| --- | --- | --- |
| 01 | [`hk_fina_indicator`](https://tushare.pro/document/2?doc_id=388) | 港股财务指标，每天全量一次，保留上一版，代码来自 hk_basic 和已有文件 |
| 03 | [`hk_basic`](https://tushare.pro/document/2?doc_id=191) | 港股名单，合并上市 L、退市 D、暂停上市 P |
| 07 | [`hk_tradecal`](https://tushare.pro/document/2?doc_id=250) | 港股交易日历，核对起止日期和缺日 |
| 38 | [`hk_daily`](https://tushare.pro/document/2?doc_id=192) | 港股日线 |
| 39 | [`hk_daily_adj`](https://tushare.pro/document/2?doc_id=339) | 港股复权日线 |
| 40 | [`hk_adjfactor`](https://tushare.pro/document/2?doc_id=401) | 港股复权因子 |

## 名单和日历抽查

2026-12-20 分页抽查中，上市、退市、暂停上市分别返回 2,785、752、0 行。日历覆盖 1980-01-01 至 2027-12-31，共 17,532 个不同日期。两张表一轮约 13 秒，含分页间隔。抽查无法确定每天的上游更新时间。

`hk_mins`、`rt_hk_k`、`hk_income`、`hk_balancesheet` 和 `hk_cashflow` 仍按通用接口调用，不在 6 项专用下载中。
