# Domestic ETFs

[中文](../../zh/tushare/etf.md)

Before retrying missing ETF minutes, verify the symbol in both the ETF directory and that day’s fund prices. Keep opening quotes separate from closed minutes.

Share `trade_cal` with mainland equities. Intersect `etf_basic` and that session’s `fund_daily` for historical minutes. Sample auctions at 09:26–09:29. From 16:00 to 22:00 refresh seven sessions of prices, adjustments, shares and auctions hourly. At 20:30 use `etf_mins` for two days of 1, 5 and 15 minute bars.

Opening snapshots query each exchange separately. Track [live coverage](realtime.md) independently of stocks.

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 11 | [`etf_basic`](https://tushare.pro/document/2?doc_id=385) | ETF master |
| 15 | [`etf_index`](https://tushare.pro/document/2?doc_id=386) | ETF indices |
| 34 | [`etf_auction`](https://tushare.pro/document/2?doc_id=369) | ETF auction |
| 35 | [`fund_daily`](https://tushare.pro/document/2?doc_id=127) | Fund prices |
| 36 | [`fund_adj`](https://tushare.pro/document/2?doc_id=199) | Fund factors, checked across pages per session |
| 37 | [`etf_share_size`](https://tushare.pro/document/2?doc_id=408) | Fund shares |
| 46 | [`etf_mins`](https://tushare.pro/document/2?doc_id=387) | ETF bars, 5 and 15 minutes |
| 48 | [`etf_mins_1min`](https://tushare.pro/document/2?doc_id=387) | ETF bars, 1 minute |
| 52 | [`rt_etf_k`](https://tushare.pro/document/2?doc_id=400) | ETF opening snapshot |
| 53 | [`rt_etf_min`](https://tushare.pro/document/2?doc_id=416) | ETF latest minute |
| 54 | [`rt_etf_min_daily`](https://tushare.pro/document/2?doc_id=470) | ETF minute repair |

[Schedule](schedule.md) · [Storage](storage.md)

## Auction mapping check

The logical name `etf_auction` calls `stk_auction` with `ts_type=ETF`. On December 20, 2026 the proxy comparison against the dedicated ETF auction endpoint yielded 2,216 rows on December 17 and 2,218 on December 18. All seven shared fields matched after alignment by code and date.
