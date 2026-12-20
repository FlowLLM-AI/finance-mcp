# 境内 ETF

[English](../../en/tushare/etf.md)

ETF 分钟线缺失时，先核对基金名单和当日行情是否都包含这个代码。开盘快照与已结束的分钟线分开看。

ETF 与股票共用 `trade_cal`。用 `etf_basic` 和当日 `fund_daily` 的交集确定历史分钟范围。09:26–09:29 取竞价，16:00–22:00 每小时查最近 7 个交易日的日线、复权、份额和竞价。20:30 从 `etf_mins` 取两天的 1、5、15 分钟数据。

实时快照按沪深分开请求，覆盖率独立于股票计算，详见[实时分钟](realtime.md)。

## 数据集

| 编号 | API | 用途和条件 |
| --- | --- | --- |
| 11 | [`etf_basic`](https://tushare.pro/document/2?doc_id=385) | 境内 ETF 名单，合并上市 L、退市 D、待上市 P |
| 15 | [`etf_index`](https://tushare.pro/document/2?doc_id=386) | ETF 跟踪的基准指数名单，不限代码 |
| 34 | [`etf_auction`](https://tushare.pro/document/2?doc_id=369) | ETF 集合竞价，调用 stk_auction 并传 ts_type=ETF |
| 35 | [`fund_daily`](https://tushare.pro/document/2?doc_id=127) | 场内基金日线，与 ETF 名单核对，单列差异 |
| 36 | [`fund_adj`](https://tushare.pro/document/2?doc_id=199) | 基金复权因子，按交易日分页并核对相邻页 |
| 37 | [`etf_share_size`](https://tushare.pro/document/2?doc_id=408) | 份额、净值和规模，仅盘后回查，记录跨日补发 |
| 46 | [`etf_mins`](https://tushare.pro/document/2?doc_id=387) | 统一 etf_mins 任务，5、15 分钟分频率保存，1 分钟见原编号 48 |
| 48 | [`etf_mins_1min`](https://tushare.pro/document/2?doc_id=387) | etf_mins 的 1 分钟输出，已并入 46，不独立调度 |
| 52 | [`rt_etf_k`](https://tushare.pro/document/2?doc_id=400) | ETF 开盘快照轮询，沪深分开，过滤过期数据 |
| 53 | [`rt_etf_min`](https://tushare.pro/document/2?doc_id=416) | ETF 最新 1 分钟线，优先取当根，持续追缺 |
| 54 | [`rt_etf_min_daily`](https://tushare.pro/document/2?doc_id=470) | ETF 当日 1 分钟线，后台逐只补缺，收盘本地核对 |

[时间线](schedule.md) · [本地文件](storage.md)

## 竞价接口核对

逻辑名称 `etf_auction` 实际调用 `stk_auction` 并传入 `ts_type=ETF`。2026-12-20 经代理与独立 ETF 竞价接口对照，12 月 17 日和 18 日分别有 2,216 和 2,218 行。按证券代码与日期对齐后，7 个共同字段均一致。
