# Workspace layout

[中文](../../zh/tushare/workspace.md)

Trace a response back to a file using the market, dataset and returned partition. A custom request can have a different partition key from a scheduled run.

By default, Tushare writes to `.finance-mcp/resource/tushare/` under the launch directory. Remote clients use the server’s [workspace.root and workspace.resource_dir](../configuration.md). Directories appear on first use.

The index for `dataset=daily` and `partition="20261218"` is `a_stock/2026/20261218/daily.json`. The trees and CSV list indexes only. Each index has one or more adjacent data files such as `daily.<revision>.parquet`, with the full SHA-256 as `revision`. See [time-based reads](storage.md).

## Root directory

A single-file partition identifies the `dataset`, `day` and `revision`. For `tushare_read`, pass that `day` as `partition`. Use [Market.file](../../../finance_mcp/plugins/finance/data/tushare/store.py) to check the path. For [live views](realtime.md) spanning several files, also retain the result and query time.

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

The trees show scheduled files across six markets. Stocks and ETFs each have 1-, 5- and 15-minute files. Check the [download and read names](../tools.md) for each frequency. New `rt_k` and `rt_etf_k` results come from manual queries only and go under `queries/`. See [retention rules](storage.md).

## Mainland stocks

Mainland stocks, ETFs and indices share `trade_cal.json`. Daily and historical minute files use the session date. `fina_indicator_vip` uses the announcement date.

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

## Mainland ETFs

ETF collection runs independently. Historical files combine securities by frequency. Live files use collection windows.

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

## Mainland indices

Index bars and daily indicators contain the full history for configured symbols. `index_weight` uses the month-end session date.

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

## Hong Kong

Financial history uses one file per security, such as `hk/hk_fina_indicator/00700.HK.json`.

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

## United States

Daily files use the US session date. Friday prices collected on Saturday in Beijing stay under Friday. An example financial file is `us/us_fina_indicator/AAPL.json`.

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

## Global indices

Configured global indices share one historical table.

```text
global/
└── index_global.json
```

## Read live files

For `a_stock/realtime/20261218/`, use the dataset keys below. For ETFs, replace `rt_` with `rt_etf_` in both columns.

| File | dataset | Meaning |
| --- | --- | --- |
| `rt_min/0945.json` | `rt_min_0945` | Original 09:45 bar |
| `rt_min_daily/1505.json` | `rt_min_daily_1505` | Records recovered at 15:05, possibly for several earlier minutes |

A repair file exists only when gaps were filled. Merge by symbol and actual bar time. The commands below require published windows.

```bash
finance-mcp tushare_read dataset=rt_min_0930 view=combined 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_0945 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_daily_1505 'partition="20261218"' limit=5
```

## Queries and runtime state

- `queries/` holds general APIs, manual live requests and filtered queries. Read with the returned `dataset` and `day`. A full overseas financial request with just a symbol still writes to its market directory.
- `.state/` holds partition locks, historical minute checkpoints in `partial/`, the session roster in `universe.json` and missing bars in `gaps.json`.
- `.pending/` tracks outstanding dates. `.observations/` logs requests and batches by Beijing date. `.quota/` coordinates request spacing for each account.
