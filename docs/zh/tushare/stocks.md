# A 股

[English](../../en/tushare/stocks.md)

某只股票少了分钟线？先看是否开市、是否停牌，以及当日 `daily` 中有没有这只股票，再逐代码、逐分钟核对。

## 先查名单，再数分钟

先按原始代码和日期查 `daily`，更名时再比对当日实际挂牌代码（[T01](pitfalls.md#t01-日线用新代码分钟线仍用旧代码)）。如果日线本身就少了一只股票，分钟文件即使通过检查也会漏掉它（[T35](pitfalls.md#t35-日线缺码会影响分钟覆盖检查)）。原始代码和换码后的覆盖情况分开报告。

交易日 09:00–09:25 每 5 分钟查询当日复权、涨跌停、盘前、ST 和停复牌。09:26–09:29 每分钟查集合竞价。16:00–22:00 每小时回看 7 个交易日，融资融券明细按沪深北核对行数，迟到时标记为 `pending` 并保留旧文件。财务指标按公告日回看 7 个自然日，包含周末。股票名单包含未上市状态 UN。

## 股票更名记录

`namechange` 按生效日 `start_date` 从新到旧读取，每页默认 900 条。同一天的记录在两次请求中的顺序可能不同。还有下一页时，先保存完整日期的记录，最后一天从下一页重新读取。偏移量只增加已接受的行数。

如果一整页都是同一天，就从原位置把请求量依次扩大到 1,800 和 3,600 条。仍然无法取全、日期乱序或跨页漏掉已见记录时，本次刷新失败，保留上一个完整版本。

## 停复牌和分钟数据

保留 `suspend_d` 的每条停复牌记录。停牌股票也纳入[实时分钟](realtime.md)核对。零成交量算已收到，缺行照常补查。收盘报告单列时段为空且没有复牌等其他事件的全天停牌代码。

20:30 根据当日及前一交易日的 `daily` 取沪深股票，分别检查 1、5、15 分钟的 241、49、17 个时点，含开盘记录。每点只允许一条。重试后仍有缺口则保留旧文件。[手动下载](../tools.md)时，1 分钟用 `stk_mins_1min`，5 和 15 分钟用 `stk_mins`。

[历史代码表](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py)按交易日选择当时挂牌的股票代码。2025-02-14 的 `daily` 同时有 `300114.SZ` 和 `302132.SZ`。两个代码各有一条有效日线，且开、高、低、收、成交量和成交额完全一致时，分钟线只取当时交易的 `300114.SZ`。两行有分歧时保留两个目标。2016-10-14 的日线只有 `601360.SH`，分钟线则查 `601313.SH`，并核对全天成交量。改码生效日起停止替换。

原始日线不变，分钟文件保留接口返回的实际代码。调整过的分区用 `raw_expected`、`expected` 和 `raw_missing` 分别记录原名单数量、调整后数量和原名单中被替换的代码。`aliases` 记录查询方向，`expected_volume` 记录需要核对的全天股数。原始代码覆盖率仍按代码和日期逐一比较。

核对股票和 ETF 竞价归属时，使用[竞价分类视图](storage.md)查看冲突与未分类代码。

## 校验已有文件

在[已开放查询的服务](overview.md)上执行，按本地存档替换日期。先对照同一交易日的两份覆盖结果。`daily` 里缺了代码时，先核对名单。日线齐全而分钟线有缺口时，再检查证券和时点。

```sh
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=stk_mins_1min 'partition="20261218"'
```

## 数据集

| 编号 | API | 用途和条件 |
| --- | --- | --- |
| 06 | [`trade_cal`](https://tushare.pro/document/2?doc_id=26) | 上交所 SSE 日历，A 股、境内 ETF、境内指数共用 |
| 09 | [`stock_basic`](https://tushare.pro/document/2?doc_id=25) | A 股名单，合并上市 L、退市 D、暂停上市 P、过会未交易 G、未上市 UN |
| 10 | [`namechange`](https://tushare.pro/document/2?doc_id=100) | 全部更名记录，回测同时检查公告日与生效区间 |
| 20 | [`daily`](https://tushare.pro/document/2?doc_id=27) | A 股原始日线，决定当天股票分钟线的代码范围 |
| 21 | [`adj_factor`](https://tushare.pro/document/2?doc_id=28) | 股票复权因子 |
| 22 | [`daily_basic`](https://tushare.pro/document/2?doc_id=32) | 每日估值、换手率和市值 |
| 23 | [`bak_basic`](https://tushare.pro/document/2?doc_id=262) | 每日股票基础信息备用表 |
| 24 | [`bak_daily`](https://tushare.pro/document/2?doc_id=255) | 备用日线行情，按交易日分页并核对相邻页 |
| 25 | [`stk_limit`](https://tushare.pro/document/2?doc_id=183) | 每只股票的涨停价和跌停价 |
| 26 | [`stk_factor`](catalog.md) | 股票技术指标 |
| 27 | [`margin_detail`](https://tushare.pro/document/2?doc_id=59) | 08:35、09:05 回查上一交易日，盘后复查最近 7 个交易日 |
| 28 | [`moneyflow`](https://tushare.pro/document/2?doc_id=170) | 个股资金流向 |
| 29 | [`fina_indicator_vip`](https://tushare.pro/document/2?doc_id=79) | A 股财务指标，与境内整表共用触发时点，按 ann_date 查公告，包含休市日 |
| 30 | [`stk_premarket`](https://tushare.pro/document/2?doc_id=329) | 盘前股本等数据 |
| 31 | [`cyq_perf`](https://tushare.pro/document/2?doc_id=293) | 每日筹码成本和获利比例 |
| 32 | [`stk_auction`](https://tushare.pro/document/2?doc_id=369) | 股票集合竞价，传 ts_type=STK |
| 33 | [`stock_st`](https://tushare.pro/document/2?doc_id=397) | 当日 ST 股票名单 |
| 45 | [`stk_mins`](https://tushare.pro/document/2?doc_id=370) | 股票 5、15 分钟线，按同日 daily 取沪深代码，分别存储 |
| 47 | [`stk_mins_1min`](https://tushare.pro/document/2?doc_id=370) | 股票 1 分钟线，按同日 daily 取沪深代码 |
| 49 | [`rt_k`](https://tushare.pro/document/2?doc_id=372) | 实时日线，仅主动查询 |
| 50 | [`rt_min`](https://tushare.pro/document/2?doc_id=374) | 按沪深上市名单检查每分钟，缺失代码单独补查 |
| 51 | [`rt_min_daily`](https://tushare.pro/document/2?doc_id=457) | 按股票合并缺口，逐只补采，15:05 核对剩余缺口 |
| 55 | [`suspend_d`](https://tushare.pro/document/2?doc_id=214) | 每日停复牌，按日期取全部 S 和 R，保留同日多事件及原始时段 |

## 融资融券数据迟到时

2026-12-20 通过代理复查 `margin_detail`。12 月 17 日沪、深、北分别返回 2,019、2,118、356 行，共 4,493 行。12 月 18 日仅沪市返回 2,019 行。全市场请求缺少任一交易所时，结果标记为 `pending`，查看 `exchange_rows` 定位缺失市场。已有完整文件保持不变，后续批次继续回查。

按 [Tushare 的更新说明](https://tushare.pro/document/2?doc_id=59)，深市和北交所的周五数据通常到周一上午才更新。每个境内交易日 08:35 和 09:05 只查上一个交易日，遇节假日向前跳过休市日。16:00–22:00 的整点批次仍回查包含当天在内的 7 个交易日。
