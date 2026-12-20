# A 股

[English](../../en/tushare/stocks.md)

某只股票少了分钟线？先看是否开市、是否停牌，以及当日 `daily` 中有没有这只股票，再逐代码、逐分钟核对。

交易日 09:00–09:25 每 5 分钟查询当日复权、涨跌停、盘前、ST 和停复牌。09:26–09:29 每分钟查集合竞价。16:00–22:00 每小时回看 7 个交易日，融资融券明细按沪深北核对行数，迟到时标记为 `pending` 并保留旧文件。财务指标按公告日回看 7 个自然日，包含周末。股票名单包含未上市状态 UN。

## 股票更名记录

`namechange` 按生效日 `start_date` 从新到旧读取，每页默认 900 条。同一天的记录在两次请求中的顺序可能不同。还有下一页时，先保存完整日期的记录，最后一天从下一页重新读取。偏移量只增加已接受的行数。

如果一整页都是同一天，就从原位置把请求量依次扩大到 1,800 和 3,600 条。仍然无法取全、日期乱序或跨页漏掉已见记录时，本次刷新失败，保留上一个完整版本。

## 停复牌和分钟数据

保留 `suspend_d` 的每条停复牌记录。只有 S 且时段为空、没有交易证据时暂停高频补缺。临停、同日有 S 和 R 或信息未知时继续检查。保留原始覆盖率。盘后新信息只用于事后核对。

20:30 根据当日及前一交易日的 `daily` 取沪深股票，分别检查 1、5、15 分钟的 241、49、17 个时点，含开盘记录。每点只允许一条。重试后仍有缺口则保留旧文件。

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
| 47 | [`stk_mins_1min`](https://tushare.pro/document/2?doc_id=370) | 股票 1 分钟线，按同日 daily 取沪深代码，与 45 共用 stk_mins 任务，不单独调度 |
| 49 | [`rt_k`](https://tushare.pro/document/2?doc_id=372) | 开盘快照轮询到达标，独立保存，不阻塞分钟采集 |
| 50 | [`rt_min`](https://tushare.pro/document/2?doc_id=374) | 优先取最新一分钟，持续追缺，满 45 秒且达到 80% 可部分发布，目标 100% |
| 51 | [`rt_min_daily`](https://tushare.pro/document/2?doc_id=457) | 后台按股票去重补缺，失败延迟重试，收盘先本地核对，齐全则跳过 |
| 55 | [`suspend_d`](https://tushare.pro/document/2?doc_id=214) | 每日停复牌，按日期取全部 S 和 R，保留同日多事件及原始时段 |

[时间线](schedule.md) · [本地文件](storage.md)

## 融资融券数据迟到时

2026-12-20 通过代理复查 `margin_detail`。12 月 17 日沪、深、北分别返回 2,019、2,118、356 行，共 4,493 行。12 月 18 日仅沪市返回 2,019 行。全市场请求缺少任一交易所时，结果标记为 `pending`，查看 `exchange_rows` 定位缺失市场。已有完整文件保持不变，后续批次继续回查。

按 [Tushare 的更新说明](https://tushare.pro/document/2?doc_id=59)，深市和北交所的周五数据通常到周一上午才更新。每个境内交易日 08:35 和 09:05 只查上一个交易日，遇节假日向前跳过休市日。16:00–22:00 的整点批次仍回查包含当天在内的 7 个交易日。
