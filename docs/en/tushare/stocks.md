# Mainland stocks

[中文](../../zh/tushare/stocks.md)

Missing minute bars for one stock? Check the trading day, suspension status and `daily` universe first. Then compare the exact symbol and minute timestamps.

## Check the roster before counting bars

Confirm the literal symbol and session in `daily`, then compare the traded symbol after any name change ([T01](pitfalls.md#t01-daily-and-minute-symbols-disagree)). If `daily` itself is short, a complete minute file can still omit a stock ([T35](pitfalls.md#t35-a-shortened-daily-roster-can-hide-missing-minute-bars)). Report raw and adjusted coverage separately.

On trading days refresh factors, price limits, premarket data, ST flags and suspension events every five minutes from 09:00 to 09:25. Sample auctions each minute from 09:26 to 09:29. At 16:00–22:00 refresh seven sessions hourly and count margin rows separately for Shanghai, Shenzhen and Beijing. Late markets produce `pending` and leave the previous file untouched. Financial indicators use seven calendar days including weekends. The stock list includes unlisted status UN.

## Stock name changes

`namechange` reads up to 900 rows at a time in descending order of effective date (`start_date`). Rows with the same date can change order between requests. When more data follows, the client keeps only complete dates and requests the last date again. The offset advances by the number of accepted rows.

If one date fills the page, the client retries at the same offset with limits of 1,800 and then 3,600 rows. If the date still does not fit, dates arrive out of order or previously seen rows disappear at a page boundary, the refresh fails and the last complete version stays available.

## Suspensions and minute data

Keep each `suspend_d` event. Include suspended stocks in [live minute](realtime.md) checks. Count zero-volume rows and repair missing rows. The closing report lists full-day suspensions with no timing or other event.

At 20:30 use `daily` for Shanghai and Shenzhen symbols over two sessions. Verify exactly 241, 49 and 17 timestamps for 1, 5 and 15 minutes including the opening record. Keep the last good file if retrying gaps fails. For [manual downloads](../tools.md), use `stk_mins_1min` for one minute and `stk_mins` for five and fifteen minutes.

Use the [listing history](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py) to select the symbol traded on the session date. On 2025-02-14, `daily` contains both `300114.SZ` and `302132.SZ`. Request only `300114.SZ` when each has one valid row and open, high, low, close, volume and amount match exactly. If the rows disagree, retain both targets. On 2016-10-14, the only daily symbol is `601360.SH`. Request minutes for `601313.SH` and verify the total volume. Stop substituting on the effective date.

Keep the original daily rows and the actual minute symbols. For adjusted partitions, `raw_expected`, `expected` and `raw_missing` record the initial roster size, adjusted size and displaced symbols. The `aliases` mapping gives the query direction. The `expected_volume` field lists the session totals to check in shares. For exact coverage, still compare each original symbol and date.

Use the [classified auction view](storage.md) to check conflicting or unclassified stock and ETF quotes.

## Check archived files

Use a [service with queries enabled](overview.md) and substitute archived dates. Compare the same session in both datasets. If `daily` lacks a symbol, check the roster first. If the daily universe is intact, investigate the missing minute slots.

```sh
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=stk_mins_1min 'partition="20261218"'
```

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 06 | [`trade_cal`](https://tushare.pro/document/2?doc_id=26) | Mainland calendar |
| 09 | [`stock_basic`](https://tushare.pro/document/2?doc_id=25) | Stock master |
| 10 | [`namechange`](https://tushare.pro/document/2?doc_id=100) | Name changes |
| 20 | [`daily`](https://tushare.pro/document/2?doc_id=27) | Daily prices |
| 21 | [`adj_factor`](https://tushare.pro/document/2?doc_id=28) | Adjustment factors |
| 22 | [`daily_basic`](https://tushare.pro/document/2?doc_id=32) | Fundamentals |
| 23 | [`bak_basic`](https://tushare.pro/document/2?doc_id=262) | Supplemental indicators |
| 24 | [`bak_daily`](https://tushare.pro/document/2?doc_id=255) | Supplemental prices, checked across pages per session |
| 25 | [`stk_limit`](https://tushare.pro/document/2?doc_id=183) | Price limits |
| 26 | [`stk_factor`](catalog.md) | Factors |
| 27 | [`margin_detail`](https://tushare.pro/document/2?doc_id=59) | Margin balances for the previous session at 08:35 and 09:05, then seven sessions after close |
| 28 | [`moneyflow`](https://tushare.pro/document/2?doc_id=170) | Cash flows |
| 29 | [`fina_indicator_vip`](https://tushare.pro/document/2?doc_id=79) | Financial indicators by announcement |
| 30 | [`stk_premarket`](https://tushare.pro/document/2?doc_id=329) | Premarket |
| 31 | [`cyq_perf`](https://tushare.pro/document/2?doc_id=293) | Cost distribution |
| 32 | [`stk_auction`](https://tushare.pro/document/2?doc_id=369) | Opening auction |
| 33 | [`stock_st`](https://tushare.pro/document/2?doc_id=397) | ST flags |
| 45 | [`stk_mins`](https://tushare.pro/document/2?doc_id=370) | Stock bars, 5 and 15 minutes |
| 47 | [`stk_mins_1min`](https://tushare.pro/document/2?doc_id=370) | Stock bars, 1 minute |
| 49 | [`rt_k`](https://tushare.pro/document/2?doc_id=372) | Live daily quote on request |
| 50 | [`rt_min`](https://tushare.pro/document/2?doc_id=374) | Latest minute |
| 51 | [`rt_min_daily`](https://tushare.pro/document/2?doc_id=457) | Minute repair |
| 55 | [`suspend_d`](https://tushare.pro/document/2?doc_id=214) | Suspension and resumption |

## Late margin records

In the December 20, 2026 proxy check, `margin_detail` returned 2,019 Shanghai, 2,118 Shenzhen and 356 Beijing rows for December 17, totaling 4,493. December 18 returned only 2,019 Shanghai rows. Full-market requests with a missing exchange return `pending`. Inspect `exchange_rows` to identify the gap. The previous complete file remains available while later batches recheck the date.

[Tushare's publication notes](https://tushare.pro/document/2?doc_id=59) explain that Friday's Shenzhen and Beijing data usually arrives on Monday morning. At 08:35 and 09:05 on mainland trading days, request only the previous open session, skipping holidays and weekends. The hourly passes from 16:00 through 22:00 still include the current session and six earlier ones.
