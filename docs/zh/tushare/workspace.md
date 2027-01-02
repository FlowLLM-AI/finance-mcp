# 工作区目录树

[English](../../en/tushare/workspace.md)

从返回结果定位文件时，按市场、数据集、实际返回的分区键查找。带参数请求的分区键可能与定时任务不同。

Tushare 默认把数据写入启动目录下的 `.finance-mcp/resource/tushare/`。修改 [workspace.root 和 workspace.resource_dir](../configuration.md) 后，以服务端配置为准。目录在首次写入时创建。

日线 `dataset=daily`、`partition="20261218"` 的索引是 `a_stock/2026/20261218/daily.json`。下文目录树和接口表只列索引。每个索引旁都有一个或多个 `daily.<revision>.parquet` 这样的数据文件，文件名中的 `revision` 是完整 SHA-256。参见[按时间读取](storage.md)。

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
├── queries/<API>/<partition>.json
├── .state/<dataset>/<partition>/
├── .pending/YYYYMMDD/<dataset>
├── .observations/YYYY-MM-DD.jsonl
└── .quota/<account>/slots.json
```

下面列出 6 个市场的定时采集文件。股票和 ETF 各有 1、5、15 分钟三种历史文件，[手动下载名与读取名](../tools.md)按频率区分。`rt_k` 和 `rt_etf_k` 只接受主动查询，新结果保存在 `queries/`。版本保留规则见[本地文件与版本](storage.md)。

## A 股

境内股票、ETF 和指数共用 `trade_cal.json`。日表和历史分钟按交易日归档，`fina_indicator_vip` 按公告日归档。

```text
a_stock/
├── namechange.json
├── stock_basic.json
├── trade_cal.json
├── YYYY/YYYYMMDD/
│   ├── adj_factor.json
│   ├── bak_basic.json
│   ├── bak_daily.json
│   ├── cyq_perf.json
│   ├── daily.json
│   ├── daily_basic.json
│   ├── fina_indicator_vip.json
│   ├── margin_detail.json
│   ├── moneyflow.json
│   ├── stk_auction.json
│   ├── stk_factor.json
│   ├── stk_limit.json
│   ├── stk_mins_1min.json
│   ├── stk_mins_5min.json
│   ├── stk_mins_15min.json
│   ├── stk_premarket.json
│   ├── stock_st.json
│   └── suspend_d.json
└── realtime/YYYYMMDD/
    ├── rt_min/
    │   └── HHMM.json
    └── rt_min_daily/
        └── HHMM.json
```

## 境内 ETF

ETF 与股票分开采集。盘后历史分钟按频率合并全市场，盘中数据按采集窗口保存。

```text
a_etf/
├── etf_basic.json
├── etf_index.json
├── YYYY/YYYYMMDD/
│   ├── etf_auction.json
│   ├── etf_mins_1min.json
│   ├── etf_mins_5min.json
│   ├── etf_mins_15min.json
│   ├── etf_share_size.json
│   ├── fund_adj.json
│   └── fund_daily.json
└── realtime/YYYYMMDD/
    ├── rt_etf_min/
    │   └── HHMM.json
    └── rt_etf_min_daily/
        └── HHMM.json
```

## 境内指数

指数日线和每日指标保存配置代码的完整历史。`index_weight` 按权重所属的月末交易日归档。

```text
a_index/
├── index_classify.json
├── index_daily.json
├── index_dailybasic.json
├── index_member_all.json
└── YYYY/YYYYMMDD/
    ├── index_weight.json
    └── sw_daily.json
```

## 港股

财务按证券保存完整历史，例如 `hk/hk_fina_indicator/00700.HK.json`。

```text
hk/
├── hk_basic.json
├── hk_tradecal.json
├── YYYY/YYYYMMDD/
│   ├── hk_adjfactor.json
│   ├── hk_daily.json
│   └── hk_daily_adj.json
└── hk_fina_indicator/
    └── <ts_code>.json
```

## 美股

日表按美股交易日归档，北京时间周六采集的周五行情仍放到周五。财务文件示例为 `us/us_fina_indicator/AAPL.json`。

```text
us/
├── us_basic.json
├── us_etf_basic.json
├── us_tradecal.json
├── YYYY/YYYYMMDD/
│   ├── us_adjfactor.json
│   ├── us_daily.json
│   ├── us_daily_adj.json
│   └── us_etf_daily.json
└── us_fina_indicator/
    └── <ts_code>.json
```

## 全球指数

配置的全球指数共用一份历史表。

```text
global/
└── index_global.json
```

## 如何读取实时文件

以 `a_stock/realtime/20261218/` 为例，文件名和读取时的 `dataset` 有不同用途。ETF 将下表中的 `rt_` 换成 `rt_etf_`。

| 文件 | dataset | 时间含义 |
| --- | --- | --- |
| `rt_min/0945.json` | `rt_min_0945` | 09:45 的原始分钟 |
| `rt_min_daily/1505.json` | `rt_min_daily_1505` | 15:05 这一批补到的记录，可包含多个早前分钟 |

补采时间与行情时间可能不同。仅在补到缺口时写文件，按证券和实际行情时间合并。下列命令需要对应窗口已发布。

```bash
finance-mcp tushare_read dataset=rt_min_0930 view=combined 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_0945 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_daily_1505 'partition="20261218"' limit=5
```

## 查询与运行状态

- `queries/` 保存通用接口、手动实时请求和带自定义筛选的查询。按返回的 `dataset` 和 `day` 读取。仅指定证券代码的港美股全量财务请求仍写入市场目录。
- `.state/` 保存 分区锁、历史分钟断点 `partial/`、当日实时名单 `universe.json` 和缺口清单 `gaps.json`。
- `.pending/` 记录待补采日期，`.observations/` 按北京时间记录请求与批次结果，`.quota/` 协调同一账户的请求间隔。
