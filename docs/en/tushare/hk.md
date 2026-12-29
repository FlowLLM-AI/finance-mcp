# Hong Kong

[中文](../../zh/tushare/hk.md)

A mainland trading day can be a Hong Kong holiday. Check `hk_tradecal` and the listing status before retrying `hk_daily`.

## Check an apparent gap

On an open session, compare `hk_basic` and `hk_daily` for the symbol and listing interval. A code in `hk_daily_adj` alone cannot establish that an unadjusted quote is missing. Check the [daily schedule](schedule.md) and the calendar sample below ([T20](pitfalls.md#t20-market-calendars-and-paginated-rosters)).

Refresh listings and calendars at 06:25, 07:25, 08:25 and 09:15 daily. The last pass moves to 09:25 on mainland holidays. Include listed, delisted and suspended listings. On `hk_tradecal` sessions refresh seven sessions hourly from 17:00 to 22:00.

After the 22:00 batch, combine listed symbols with existing financial files. Refresh full histories from 20100101 through today, one symbol at a time. Keep the current file on empty results or missing historical report keys. After a successful replacement, find the previous version in the [partition state directory](storage.md).

## Check archived files

Use a [service with queries enabled](overview.md) and substitute archived dates. Check the Hong Kong calendar first, then the daily archive. Financial partitions use literal codes. The single quotes preserve the `!` that distinguishes two issuers.

```sh
finance-mcp tushare_coverage dataset=hk_tradecal
finance-mcp tushare_coverage dataset=hk_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=hk_fina_indicator 'partition="00013!.HK"'
```

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 01 | [`hk_fina_indicator`](https://tushare.pro/document/2?doc_id=388) | Hong Kong financials |
| 03 | [`hk_basic`](https://tushare.pro/document/2?doc_id=191) | Hong Kong stocks |
| 07 | [`hk_tradecal`](https://tushare.pro/document/2?doc_id=250) | Hong Kong calendar |
| 38 | [`hk_daily`](https://tushare.pro/document/2?doc_id=192) | Hong Kong prices |
| 39 | [`hk_daily_adj`](https://tushare.pro/document/2?doc_id=339) | Adjusted prices |
| 40 | [`hk_adjfactor`](https://tushare.pro/document/2?doc_id=401) | Adjustment factors |

## Listings and calendar sample

On December 20, 2026 paged requests returned 2,785 listed, 752 delisted and zero suspended listings. The calendar covered 17,532 distinct dates from January 1, 1980 through December 31, 2027. Both tables took about 13 seconds together including page intervals. This sample does not establish publication times.

`hk_mins`, `rt_hk_k`, `hk_income`, `hk_balancesheet` and `hk_cashflow` remain general calls outside the six dedicated datasets.
