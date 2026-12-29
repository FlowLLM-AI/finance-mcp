# Quota and measurement

[中文](../../zh/tushare/limits.md)

Missing rows and rejected requests call for different checks. Inspect pagination boundaries for truncation and shared account limits for throttling.

Processes using the same `TUSHARE_TOKEN` share rate limits through a common resource directory. The default is `TUSHARE_RPM=300`. Stock and ETF snapshots have minimum intervals of 3 and 1.5 seconds respectively. The two minute repair streams share 180 requests per minute. Pagination and HTTP retries count. Deployments with separate resource directories need separate budgets even if they share a token.

On mainland trading days from 09:20 to 15:10, pause unrelated scheduled traffic. The designated premarket and auction requests still run. First observation records local availability only.

For a short result, check `pages` in the [catalog](catalog.md) and compare unique keys across pages. For a delayed scheduled run, check the [protected window](schedule.md) before changing `TUSHARE_RPM`. The 420 RPM rows below describe a dated experiment. The default remains 300.

## Proxy sample · 2026-12-20

An isolated Sunday trial covered 54 entries, minute repairs, US financials, minute repairs again and a mixed evening batch. The 1,494 requests below plus seven snapshot comparisons returned no HTTP or business errors. US financials included 364 successful empty responses. Suspension events were sampled separately. This short test cannot establish sustained limits or opening performance.

| Target RPM | Requests | Actual RPM | P95 ms |
| --- | --- | --- | --- |
| 180 | 54 | 180.1 | 790 |
| 300 | 300 | 298.7 | 310 |
| 420 | 420 | 416.3 | 349 |
| 420 | 420 | 417.5 | 219 |
| 300 | 300 | 270.3 | 1310 |

## Automatic pagination

The [catalog](catalog.md) enables `pages: true` for 24 dedicated datasets and one general API. Each query below starts at offset zero. The two auctions share one upstream API with separate `STK` and `ETF` filters.

| Query scope | Datasets |
| --- | --- |
| Keep each effective date together | [`namechange`](stocks.md) |
| One full table each | `hk_tradecal`, `us_tradecal`, `us_basic`, `us_etf_basic` |
| HK listing status or historical and current industry membership | `hk_basic`, `index_member_all` |
| Full history per index | `index_daily`, `index_dailybasic`, `index_global` |
| Financial history per security | `hk_fina_indicator`, `us_fina_indicator` |
| Mainland stocks and ETFs per session | `bak_daily`, `fund_adj`, `stk_auction`, `etf_auction`, `suspend_d` |
| HK stocks per session | `hk_daily`, `hk_daily_adj`, `hk_adjfactor` |
| US stocks and ETFs per session | `us_daily`, `us_daily_adj`, `us_adjfactor`, `us_etf_daily` |
| Caller filters, no schedule | `fund_manager` |

`namechange` starts at 900 rows and re-reads the final effective date. The other 24 datasets request 1,000 rows per page. A full page or the provider's `has_more` flag triggers another request. For pages with at least two rows, the next request repeats the final row. Both copies must match in full and count once. A single-row page advances by one. This detects shifts at page boundaries but cannot prove upstream completeness.

The component controls `offset` and `limit` during downloads. Both remain available for local reads with `tushare_read`. Empty intermediate pages, repeated pages, schema changes, mismatched boundaries or fewer rows than promised stop publication and preserve the previous version. Dedicated datasets also check record keys. See [US conflicts](us-global.md).

### Pagination checks on 2026-12-20

Two runs sampled all 25 datasets. Daily queries used December 17 and 18 respectively. Each index API used one code. Financials used `00700.HK` and `AAPL`, and fund managers used `110011.OF`. Under the original unique-key check, 23 passed in the first run. One ticker conflicted in `us_daily` and 12 in `us_etf_daily`. All 25 passed in the second run. The record keys below matched local archives in both directions. These samples do not establish completeness for all historical partitions.

| Dataset | First run rows | Second run rows |
| --- | ---: | ---: |
| `namechange` | 14,297 | 14,297 |
| `us_etf_basic` | 6,981 | 6,981 |
| `bak_daily` | 5,587 | 5,589 |
| `fund_adj` | 2,251 | 2,252 |
