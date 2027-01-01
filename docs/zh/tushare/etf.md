# 境内 ETF

[English](../../en/tushare/etf.md)

ETF 分钟线缺失时，先核对基金名单和当日行情是否都包含这个代码。遇到转型基金，还需核对旧代码的挂牌区间。

## 该查哪份名单？

历史分钟先查基金当时的挂牌区间（[T02](pitfalls.md#t02-基金转型份额与代码变体)）。实时分钟看当天固定的 ETF 名单。竞价缺一只基金时，用 `view=classified` 同时核对股票和 ETF 返回的记录（[T09](pitfalls.md#t09-竞价缺口不一定是漏采)）。

ETF 与股票共用 `trade_cal`。用 `etf_basic` 和当日 `fund_daily` 的交集确定历史分钟范围。09:26–09:29 取竞价，16:00–22:00 每小时查最近 7 个交易日的日线、复权、份额和竞价。20:30 的任务取两个交易日的分钟线。[手动下载](../tools.md)时，1 分钟用 `etf_mins_1min`，5 和 15 分钟用 `etf_mins`。

历史覆盖、补缺扫描和巡检只从校验过的 `etf_basic` 版本取不重复的证券代码。同一代码的上市状态有分歧时，代码仍计一次。历史名单由当日 `fund_daily` 和挂牌区间规则确定。目录代码缺失、日线价格表有冲突时仍会报错。盘中名单另见 [T40](pitfalls.md#t40-etf-标记为-l-时可能还没上市交易)。

基金转型后，旧代码可能从 `etf_basic` 消失。按[历史挂牌区间](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py)补入当日 `fund_daily` 中有有效行情的旧代码。只有新旧两条日线的开、高、低、收、成交量和成交额逐项相同，才从分钟名单中移除后来上市的代码。此时分钟成交量之和必须等于日线成交量乘 100，差一份也保留待核。

2020-02-25 的日量例外仅适用于 [T33](pitfalls.md#t33-日线可能停在尾盘之前) 的 `184801.SZ` 和 [T34](pitfalls.md#t34-交易日内的基金日线可能少了尾盘) 的四只基金，还须核实次日 `fund_daily` 的前收价和各频率的尾盘记录。已核对的日量与收盘差异可通过 [T34 基金视图](storage.md) 读取独立参考值。

当日线只有加长代码时，按 `FUND_DAILY_VARIANTS` 中核实过的代码对和日期处理。例如 2013-02-04 的日线代码是 `1601231.SZ`。分钟下载和覆盖检查使用 `etf_basic` 里的 `160123.SZ`，通过 `aliases` 记录对应关系，并用原始日线核对成交量。两种写法同时出现时优先使用六位代码本身的日线。

根据[基金开元终止上市公告](https://static.cninfo.com.cn/finalpage/2013-02-07/62120536.PDF)，`184688.SZ` 的权益登记日是 2013-02-08，终止上市日是 2013-02-18。即使分钟接口返回空表，2 月 8 日仍需纳入覆盖检查。

例如 2013-04-02 的 `150043.SZ` 是当时交易的 B 份额，文件保留该代码。`historical_share_classes` 单独记录与后来上市的 `160513.SZ` 的关系。不能据此把两种份额拼成同一条收益曲线。

实时分钟按当天已上市的沪深 ETF 名单逐只核对，覆盖率独立于股票计算，详见[实时分钟](realtime.md)。

核对股票和 ETF 竞价归属时，使用[竞价分类视图](storage.md)查看冲突与未分类代码。

## 校验已有文件

在[已开放查询的服务](overview.md)上执行，按本地存档替换日期。先查 `etf_basic` 静态名单，再比较同一交易日的日线和一分钟线。检查的是历史分钟的依赖，盘中名单另见[实时分钟](realtime.md)。

```sh
finance-mcp tushare_coverage dataset=etf_basic
finance-mcp tushare_coverage dataset=fund_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=etf_mins_1min 'partition="20261218"'
```

## 数据集

| 编号 | API | 用途和条件 |
| --- | --- | --- |
| 11 | [`etf_basic`](https://tushare.pro/document/2?doc_id=385) | 境内 ETF 名单，合并上市 L、退市 D、待上市 P |
| 15 | [`etf_index`](https://tushare.pro/document/2?doc_id=386) | ETF 跟踪的基准指数名单，不限代码 |
| 34 | [`etf_auction`](https://tushare.pro/document/2?doc_id=369) | ETF 集合竞价，调用 stk_auction 并传 ts_type=ETF |
| 35 | [`fund_daily`](https://tushare.pro/document/2?doc_id=127) | 场内基金日线，与 ETF 名单核对，单列差异 |
| 36 | [`fund_adj`](https://tushare.pro/document/2?doc_id=199) | 基金复权因子，按交易日分页并核对相邻页 |
| 37 | [`etf_share_size`](https://tushare.pro/document/2?doc_id=408) | 份额、净值和规模，09:15 仅补上一交易日缺失分区，盘后照常回查 |
| 46 | [`etf_mins`](https://tushare.pro/document/2?doc_id=387) | ETF 5、15 分钟线，分频率保存 |
| 48 | [`etf_mins_1min`](https://tushare.pro/document/2?doc_id=387) | ETF 1 分钟线，按当日基金日线和 ETF 名单核对代码 |
| 52 | [`rt_etf_k`](https://tushare.pro/document/2?doc_id=400) | ETF 实时日线，仅主动查询 |
| 53 | [`rt_etf_min`](https://tushare.pro/document/2?doc_id=416) | ETF 最新 1 分钟线，优先取当根，持续追缺 |
| 54 | [`rt_etf_min_daily`](https://tushare.pro/document/2?doc_id=470) | ETF 当日 1 分钟线，逐只补采，15:05 核对剩余缺口 |

## 竞价接口核对

逻辑名称 `etf_auction` 实际调用 `stk_auction` 并传入 `ts_type=ETF`。2026-12-20 经代理与独立 ETF 竞价接口对照，12 月 17 日和 18 日分别有 2,216 和 2,218 行。按证券代码与日期对齐后，7 个共同字段均一致。
