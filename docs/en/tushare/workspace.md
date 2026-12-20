# Workspace layout

[中文](../../zh/tushare/workspace.md)

Trace a response back to a file using the market, dataset and returned partition. A custom request can have a different partition key from a scheduled run.

By default, Tushare writes to `.finance-mcp/resource/tushare/` under the launch directory. Remote clients use the server’s [workspace_dir and resource_dir](../configuration.md). Directories appear on first use.

[Catalog](catalog.md) · [Schedule](schedule.md) · [Retention and recovery](storage.md)

## Root directory

```text
<workspace_dir>/<resource_dir>/tushare/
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

The six markets cover 55 dedicated APIs. Two historical APIs each produce both 5-minute and 15-minute files, giving 57 path templates. The trees show current files. Reference and daily tables retain up to six earlier versions. Overseas financials, historical minutes and live windows keep one version per file.

## Mainland stocks

Mainland stocks, ETFs and indices share `trade_cal.parquet`. Daily and historical minute files use the session date. `fina_indicator_vip` uses the announcement date.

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
    ├── rt_k.parquet
    ├── rt_min/
    │   └── HHMM.parquet
    └── rt_min_daily/
        └── HHMM.parquet
```

## Mainland ETFs

ETF collection runs independently. Historical files combine securities by frequency. Live files use collection windows.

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
    ├── rt_etf_k.parquet
    ├── rt_etf_min/
    │   └── HHMM.parquet
    └── rt_etf_min_daily/
        └── HHMM.parquet
```

## Mainland indices

Index bars and daily indicators contain the full history for configured symbols. `index_weight` uses the month-end session date.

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

## Hong Kong

Financial history uses one file per security, such as `hk/hk_fina_indicator/00700.HK.parquet`.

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

## United States

Daily files use the US session date. Friday prices collected on Saturday in Beijing stay under Friday. An example financial file is `us/us_fina_indicator/AAPL.parquet`.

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

## Global indices

Configured global indices share one historical table.

```text
global/
└── index_global.parquet
```

## Read live files

For `a_stock/realtime/20261218/`, use the dataset keys below. For ETFs, replace `rt_` with `rt_etf_` in both columns.

| File | dataset | Meaning |
| --- | --- | --- |
| `rt_k.parquet` | `rt_k_0930` | One opening snapshot even when retried |
| `rt_min/0945.parquet` | `rt_min_0945` | Original 09:45 bar |
| `rt_min_daily/1505.parquet` | `rt_min_daily_1505` | Records recovered at 15:05, possibly for several earlier minutes |

A repair file exists only when gaps were filled. Merge by symbol and actual bar time. The commands below require published windows.

```bash
finance-mcp tushare_read dataset=rt_k_0930 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_0945 'partition="20261218"' limit=5
finance-mcp tushare_read dataset=rt_min_daily_1505 'partition="20261218"' limit=5
```

## Queries and runtime state

- `queries/` holds general APIs, manual live requests and filtered queries. Read with the returned `dataset` and `day`. A full overseas financial request with just a symbol still writes to its market directory.
- `.state/` holds `info.json`, historical minute checkpoints in `partial/`, incomplete live data in `received.parquet` and missing bars in `gaps.json`.
- `.pending/` tracks outstanding dates. `.observations/` logs requests and batches by Beijing date. `.quota/` coordinates request spacing for each account.

**Switching layouts**　Keep older live files with their state directory. Reads check their original location and verify the requested revision. New windows use the paths above. Files are not moved automatically.
