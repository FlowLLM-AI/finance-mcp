# US and global indices

[中文](../../zh/tushare/us-global.md)

Run four hourly checks ending five minutes before the regular New York open, at 18:25–21:25 or 19:25–22:25 Beijing time. Use `us_tradecal` and XNYS closing times, including early closes. From the actual close refresh seven sessions hourly until six hours after the regular close (04:00 or 05:00 the next morning). On mainland trading days combine checks after 09:00 into one at 15:10. Saturday morning data belongs to Friday.

At 15:15 refresh US financials from 20100101 through yesterday. Exclude ETFs. A proxy check on 2026-12-20 found 6,981 `us_etf_basic` rows with pagination versus 6,000 without it.

Refresh full histories for seven global indices every two hours. Skip 10:00, 12:00 and 14:00 on mainland trading days. Track each index’s latest session separately.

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

[Schedule](schedule.md) · [Storage](storage.md)
