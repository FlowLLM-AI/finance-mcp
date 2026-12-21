# 境内 ETF

[English](../../en/tushare/etf.md)

ETF 分钟线缺失时，先核对基金名单和当日行情是否都包含这个代码。遇到转型基金，还需核对旧代码的挂牌区间。

ETF 与股票共用 `trade_cal`。用 `etf_basic` 和当日 `fund_daily` 的交集确定历史分钟范围。09:26–09:29 取竞价，16:00–22:00 每小时查最近 7 个交易日的日线、复权、份额和竞价。20:30 的任务取两个交易日的分钟线。[手动下载](../tools.md)时，1 分钟用 `etf_mins_1min`，5 和 15 分钟用 `etf_mins`。

基金转型后，旧代码可能从 `etf_basic` 消失。按[历史挂牌区间](../../../finance_mcp/components/tushare/aliases.py)补入当日 `fund_daily` 中有有效行情的旧代码。只有新旧两条日线的开、高、低、收、成交量和成交额逐项相同，才从分钟名单中移除后来上市的代码。此时分钟成交量之和必须等于日线成交量乘 100，差一份也保留待核。

例如 2013-04-02 的 `150043.SZ` 是当时交易的 B 份额，文件保留该代码。`historical_share_classes` 单独记录与后来上市的 `160513.SZ` 的关系。不能据此把两种份额拼成同一条收益曲线。

实时分钟按当天已上市的沪深 ETF 名单逐只核对，覆盖率独立于股票计算，详见[实时分钟](realtime.md)。

核对股票和 ETF 竞价归属时，使用[竞价分类视图](storage.md)查看冲突与未分类代码。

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
| 52 | [`rt_etf_k`](https://tushare.pro/document/2?doc_id=400) | ETF 实时日线，仅主动查询 |
| 53 | [`rt_etf_min`](https://tushare.pro/document/2?doc_id=416) | ETF 最新 1 分钟线，优先取当根，持续追缺 |
| 54 | [`rt_etf_min_daily`](https://tushare.pro/document/2?doc_id=470) | ETF 当日 1 分钟线，后台逐只补缺，收盘本地核对 |

[时间线](schedule.md) · [本地文件](storage.md)

## 竞价接口核对

逻辑名称 `etf_auction` 实际调用 `stk_auction` 并传入 `ts_type=ETF`。2026-12-20 经代理与独立 ETF 竞价接口对照，12 月 17 日和 18 日分别有 2,216 和 2,218 行。按证券代码与日期对齐后，7 个共同字段均一致。
