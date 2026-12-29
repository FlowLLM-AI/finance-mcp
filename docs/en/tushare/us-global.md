# US and global indices

[中文](../../zh/tushare/us-global.md)

For a file received on Saturday morning in Shanghai, start with Friday’s US trading date. For global indices, check the latest date for each code.

## Choose the partition date

Use `us_tradecal` to identify the US session ([T20](pitfalls.md#t20-market-calendars-and-paginated-rosters)). Compare `us_daily` and `us_etf_daily` separately. If the same key has conflicting values, inspect the [consensus view](storage.md) and report the disputed fields ([T13](pitfalls.md#t13-conflicting-values-under-one-key)).

Run four hourly checks ending five minutes before the regular New York open, at 18:25–21:25 or 19:25–22:25 Beijing time. Use `us_tradecal` and XNYS closing times, including early closes. From the actual close refresh seven sessions hourly until six hours after the regular close (04:00 or 05:00 the next morning). On mainland trading days combine checks after 09:00 into one at 15:10. Saturday morning data belongs to Friday.

At 15:15 refresh US financials from 20100101 through yesterday. Exclude ETFs. Keep the [previous version](storage.md) of each financial history. A proxy check on 2026-12-20 found 6,981 `us_etf_basic` rows with pagination versus 6,000 without it.

Refresh full histories for seven global indices every two hours. Skip 10:00, 12:00 and 14:00 on mainland trading days. Track each index’s latest session separately.

## Check archived files

Use a [service with queries enabled](overview.md) and substitute archived dates. Use the New York session date for US quotes. Compare raw and consensus coverage for the same partition and inspect field conflicts. `index_global` uses a single table.

```sh
finance-mcp tushare_coverage dataset=us_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=us_daily 'partition="20261218"' view=consensus
finance-mcp tushare_coverage dataset=index_global
```

`partition.disputed_keys` counts keys with disagreements. To inspect individual columns, read the first page below and check each row’s `conflict_fields`. Coverage still reports `complete=false` when it collapsed duplicate rows.

```sh
finance-mcp tushare_read dataset=us_daily 'partition="20261218"' view=consensus 'columns=["ts_code","close","conflict_fields"]' limit=5
```

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 02 | [`us_fina_indicator`](https://tushare.pro/document/2?doc_id=393) | US financials |
| 04 | [`us_basic`](https://tushare.pro/document/2?doc_id=252) | US stocks |
| 05 | [`us_etf_basic`](https://tushare.pro/document/2?doc_id=504) | US ETFs |
| 08 | [`us_tradecal`](https://tushare.pro/document/2?doc_id=253) | US calendar |
| 14 | [`index_global`](https://tushare.pro/document/2?doc_id=211) | Global history |
| 41 | [`us_etf_daily`](https://tushare.pro/document/2?doc_id=506) | US ETF prices |
| 42 | [`us_daily`](https://tushare.pro/document/2?doc_id=254) | US prices |
| 43 | [`us_daily_adj`](https://tushare.pro/document/2?doc_id=338) | Adjusted prices |
| 44 | [`us_adjfactor`](https://tushare.pro/document/2?doc_id=402) | Adjustment factors |

## Duplicate listings and daily conflicts

`us_basic` collapses rows only when every field matches. Different listings of the same ticker remain separate. A proxy check on 2026-12-20 returned 24,111 rows and 24,110 distinct listings. Requesting `534425` alone also returned two identical rows.

Daily keys include ticker and session. The `us_adjfactor` key also includes exchange. Each single-ticker, single-session request below returned two rows in one response with `has_more=false`.

| Dataset | Ticker | Session | Examples of different values |
| --- | --- | --- | --- |
| `us_daily` | NVVE | 2026-12-17 | Turnover ratio, total market value |
| `us_etf_daily` | BUXX | 2026-12-17 | Previous close, volume |
| `us_daily_adj` | XRPNW | 2026-10-12 | Previous close, price change |
| `us_adjfactor` | AU | 2026-01-05 | Cumulative factor on the same exchange |

For `XRPNW`, one row lacked the previous close, change and percentage change. All its known fields matched the complete row, which was retained. `NVVE`, `BUXX` and `AU` had different non-null values. Both source rows remain in the same file and the partition is marked `conflicted`. See [conflict handling and reads](storage.md). Row order cannot establish which price or factor is correct.
