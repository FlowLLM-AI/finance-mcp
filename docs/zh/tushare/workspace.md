# 工作区目录树

[English](../../en/tushare/workspace.md)

从返回结果定位文件时，按市场、数据集、实际返回的分区键查找。带参数请求的分区键可能与定时任务不同。

Tushare 默认把数据写入启动目录下的 `.finance-mcp/resource/tushare/`。修改 [workspace.root 和 workspace.resource_dir](../configuration.md) 后，以服务端配置为准。目录在首次写入时创建。

例如，标准日线下载的 `dataset=daily` 和 `partition="20261218"` 对应 `a_stock/2026/20261218/daily.parquet`。直接读文件前，先从[分区信息](storage.md)确认版本。

## 根目录

单个文件的分区信息包含 `dataset`、`day` 和 `revision`。调用 `tushare_read` 时把 `day` 作为 `partition` 传入。核对文件路径时请看 [Market.file](../../../finance_mcp/plugins/finance/data/tushare/store.py)。跨文件的[实时视图](realtime.md)还要保存查询结果和时间。

```text
<workspace.root>/<workspace.resource_dir>/tushare/
├── a_stock/
├── a_etf/
├── a_index/
├── hk/
├── us/
├── global/
├── queries/<API>/<partition>.parquet
├── .state/<dataset>/<partition>/
├── .pending/YYYYMMDD/<dataset>
├── .observations/YYYY-MM-DD.jsonl
└── .quota/<account>/slots.json
```

下面列出 6 个市场的定时采集文件。股票和 ETF 各有 1、5、15 分钟三种历史文件，[手动下载名与读取名](../tools.md)按频率区分。`rt_k` 和 `rt_etf_k` 只接受主动查询，新结果保存在 `queries/`。版本保留规则见[本地文件与版本](storage.md)。

## A 股

境内股票、ETF 和指数共用 `trade_cal.parquet`。日表和历史分钟按交易日归档，`fina_indicator_vip` 按公告日归档。

```text
a_stock/
├── namechange.parquet
├── stock_basic.parquet
├── trade_cal.parquet
├── YYYY/YYYYMMDD/
│   ├── adj_factor.parquet
│   ├── bak_basic.parquet
│   ├── bak_daily.parquet
│   ├── cyq_perf.parquet
│   ├── daily.parquet
│   ├── daily_basic.parquet
│   ├── fina_indicator_vip.parquet
│   ├── margin_detail.parquet
│   ├── moneyflow.parquet
│   ├── stk_auction.parquet
│   ├── stk_factor.parquet
│   ├── stk_limit.parquet
│   ├── stk_mins_1min.parquet
│   ├── stk_mins_5min.parquet
│   ├── stk_mins_15min.parquet
│   ├── stk_premarket.parquet
│   ├── stock_st.parquet
│   └── suspend_d.parquet
└── realtime/YYYYMMDD/
    ├── rt_min/
    │   └── HHMM.parquet
    └── rt_min_daily/
        └── HHMM.parquet
```

## 境内 ETF

ETF 与股票分开采集。盘后历史分钟按频率合并全市场，盘中数据按采集窗口保存。

```text
a_etf/
├── etf_basic.parquet
├── etf_index.parquet
├── YYYY/YYYYMMDD/
│   ├── etf_auction.parquet
│   ├── etf_mins_1min.parquet
│   ├── etf_mins_5min.parquet
│   ├── etf_mins_15min.parquet
│   ├── etf_share_size.parquet
│   ├── fund_adj.parquet
│   └── fund_daily.parquet
└── realtime/YYYYMMDD/
    ├── rt_etf_min/
    │   └── HHMM.parquet
    └── rt_etf_min_daily/
        └── HHMM.parquet
```

## 境内指数

指数日线和每日指标保存配置代码的完整历史。`index_weight` 按权重所属的月末交易日归档。

```text
a_index/
├── index_classify.parquet
├── index_daily.parquet
├── index_dailybasic.parquet
├── index_member_all.parquet
└── YYYY/YYYYMMDD/
    ├── index_weight.parquet
    └── sw_daily.parquet
```

## 港股

财务按证券保存完整历史，例如 `hk/hk_fina_indicator/00700.HK.parquet`。

```text
hk/
├── hk_basic.parquet
├── hk_tradecal.parquet
├── YYYY/YYYYMMDD/
│   ├── hk_adjfactor.parquet
│   ├── hk_daily.parquet
│   └── hk_daily_adj.parquet
└── hk_fina_indicator/
    └── <ts_code>.parquet
```

## 美股

日表按美股交易日归档，北京时间周六采集的周五行情仍放到周五。财务文件示例为 `us/us_fina_indicator/AAPL.parquet`。

```text
us/
├── us_basic.parquet
├── us_etf_basic.parquet
├── us_tradecal.parquet
├── YYYY/YYYYMMDD/
│   ├── us_adjfactor.parquet
│   ├── us_daily.parquet
│   ├── us_daily_adj.parquet
│   └── us_etf_daily.parquet
└── us_fina_indicator/
    └── <ts_code>.parquet
```

## 全球指数

配置的全球指数共用一份历史表。

```text
global/
└── index_global.parquet
```

## 如何读取实时文件

以 `a_stock/realtime/20261218/` 为例，文件名和读取时的 `dataset` 有不同用途。ETF 将下表中的 `rt_` 换成 `rt_etf_`。

| 文件 | dataset | 时间含义 |
| --- | --- | --- |
| `rt_min/0945.parquet` | `rt_min_0945` | 09:45 的原始分钟 |
| `rt_min_daily/1505.parquet` | `rt_min_daily_1505` | 15:05 这一批补到的记录，可包含多个早前分钟 |

补采时间与行情时间可能不同。仅在补到缺口时写文件，按证券和实际行情时间合并。下列命令需要对应窗口已发布。

```bash
finance-mcp tushare_read dataset=rt_min_0930 view=combined 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_0945 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_daily_1505 'partition="20261218"' limit=5
```

## 查询与运行状态

- `queries/` 保存通用接口、手动实时请求和带自定义筛选的查询。按返回的 `dataset` 和 `day` 读取。仅指定证券代码的港美股全量财务请求仍写入市场目录。
- `.state/` 保存 `info.json`、历史分钟断点 `partial/`、当日实时名单 `universe.json` 和缺口清单 `gaps.json`。
- `.pending/` 记录待补采日期，`.observations/` 按北京时间记录请求与批次结果，`.quota/` 协调同一账户的请求间隔。
