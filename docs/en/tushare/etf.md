# Domestic ETFs

[中文](../../zh/tushare/etf.md)

Before retrying missing ETF minutes, verify the symbol in both the ETF directory and that day’s fund prices. For converted funds, check the earlier symbol’s listing interval too.

## Which list should I check?

For historical bars, start with the fund’s listing period ([T02](../../zh/tushare/pitfalls.md#t02-基金转型份额与代码变体)). For live bars, use the day’s fixed ETF roster. For an auction gap, check both the equity and ETF results with `view=classified` ([T09](../../zh/tushare/pitfalls.md#t09-竞价缺口不一定是漏采)).

Share `trade_cal` with mainland equities. Intersect `etf_basic` and that session’s `fund_daily` for historical minutes. Sample auctions at 09:26–09:29. From 16:00 to 22:00 refresh seven sessions of prices, adjustments, shares and auctions hourly. The 20:30 job fetches two sessions. For [manual downloads](../tools.md), use `etf_mins_1min` for one minute and `etf_mins` for five and fifteen minutes.

For historical coverage, gap scans and audits, use the distinct codes in a verified `etf_basic` revision. Conflicting status rows still establish a single code. Only that session’s `fund_daily` and the dated conversion rules establish historical membership. A missing code or a conflicting daily price table still blocks verification. For live membership see [T40](../../zh/tushare/pitfalls.md#t40-etf-标记为-l-时可能还没上市交易).

After a fund conversion, `etf_basic` can omit an earlier listing. Include its valid `fund_daily` row during its [trading interval](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py). Remove the later symbol from the minute roster only when the two daily rows match exactly on open, high, low, close, volume and amount. In that case minute volume must sum to daily volume times 100. Even a one-unit difference requires review.

The volume exceptions apply only on 2020-02-25 to `184801.SZ` in [T33](../../zh/tushare/pitfalls.md#t33-日线可能停在尾盘之前) and the four funds in [T34](../../zh/tushare/pitfalls.md#t34-交易日内的基金日线可能少了尾盘). Verify the next session’s `fund_daily` previous close and the closing bars at each frequency. See the [T34 fund view](storage.md) for separate references to checked volume and closing discrepancies.

When only an extended daily code appears, check the dated pairs in `FUND_DAILY_VARIANTS`. For example, on 2013-02-04 the daily code was `1601231.SZ`. Minute downloads and coverage checks use `160123.SZ` from `etf_basic`, record the pair in `aliases` and check total volume against the original daily row. A six-digit daily quote takes precedence if both exist.

For `184688.SZ`, the [termination notice](https://static.cninfo.com.cn/finalpage/2013-02-07/62120536.PDF) identifies 2013-02-08 as the record date and 2013-02-18 as the end of the listing. Keep the February 8 session in coverage checks even when the minute API returns no rows.

On 2013-04-02 the traded B share was `150043.SZ`. The file keeps this code. The `historical_share_classes` field records its relationship with the later listing `160513.SZ` separately. Keep returns for the two classes separate.

Check each live minute against the listed Shanghai and Shenzhen ETF roster. Track [live coverage](realtime.md) independently of stocks.

Use the [classified auction view](storage.md) to check conflicting or unclassified stock and ETF quotes.

## Check archived files

Use a [service with queries enabled](overview.md) and substitute archived dates. Check the static `etf_basic` roster, then compare the daily and one-minute files for one session. These are historical dependencies. The [live roster](realtime.md) is separate.

```sh
finance-mcp tushare_coverage dataset=etf_basic
finance-mcp tushare_coverage dataset=fund_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=etf_mins_1min 'partition="20261218"'
```

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 11 | [`etf_basic`](https://tushare.pro/document/2?doc_id=385) | ETF master |
| 15 | [`etf_index`](https://tushare.pro/document/2?doc_id=386) | ETF indices |
| 34 | [`etf_auction`](https://tushare.pro/document/2?doc_id=369) | ETF auction |
| 35 | [`fund_daily`](https://tushare.pro/document/2?doc_id=127) | Fund prices |
| 36 | [`fund_adj`](https://tushare.pro/document/2?doc_id=199) | Fund factors, checked across pages per session |
| 37 | [`etf_share_size`](https://tushare.pro/document/2?doc_id=408) | Fund shares, with a 09:15 check for a missing prior session and regular evening refreshes |
| 46 | [`etf_mins`](https://tushare.pro/document/2?doc_id=387) | ETF bars, 5 and 15 minutes |
| 48 | [`etf_mins_1min`](https://tushare.pro/document/2?doc_id=387) | ETF bars, 1 minute |
| 52 | [`rt_etf_k`](https://tushare.pro/document/2?doc_id=400) | Live daily ETF quote on request |
| 53 | [`rt_etf_min`](https://tushare.pro/document/2?doc_id=416) | ETF latest minute |
| 54 | [`rt_etf_min_daily`](https://tushare.pro/document/2?doc_id=470) | ETF minute repair |

## Auction mapping check

The logical name `etf_auction` calls `stk_auction` with `ts_type=ETF`. On December 20, 2026 the proxy comparison against the dedicated ETF auction endpoint yielded 2,216 rows on December 17 and 2,218 on December 18. All seven shared fields matched after alignment by code and date.
