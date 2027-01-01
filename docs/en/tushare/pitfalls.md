# Tushare data pitfalls

[中文](../../zh/tushare/pitfalls.md)

Check the session and instrument first, then missing rows and fields, then values. Examples use archive and historical endpoint checks from December 21–31, 2026. Sessions use the local exchange date. Schedules use Beijing time. Entitlements, request time and archive versions can change the results.

For a quick comparison, start with [T01](#t01-daily-and-minute-symbols-disagree) for renamed symbols, [T06](#t06-all-slots-present-volume-still-differs) for volume mismatches, [T13](#t13-conflicting-values-under-one-key) for conflicting rows or [T35](#t35-a-shortened-daily-roster-can-hide-missing-minute-bars) for a short daily roster. Search the [data catalog](../sources.md) by case ID to find the affected APIs.

To reproduce a case, start with `dataset`, `partition`, `view` and the query time. Save the original file version, comparison data and differences. Run a [read-only check](schedule.md) first, then consult the [revision history](storage.md) to see whether the recorded correction applies to this partition.

| Symptom | Start here | Decision |
| --- | --- | --- |
| Missing or repeated symbol | [Instrument identity](#instrument-identity) | Verify the listing period and share class |
| Files exist but the backtest has gaps | [Minutes and auctions](#minutes-and-auctions) | Check every slot by symbol, date and frequency |
| Nulls, unusual prices or revised values | [Fields and versions](#fields-and-versions) | Record the evidence and retain the original |
| Successful job with no rows | [Publication and coverage](#publication-and-coverage) | Separate holidays, delays, lack of coverage and failed requests |
| Tables disagree on row counts or symbols | [Cross-table checks](#cross-table-checks) | Verify markets, timestamps, pagination and keys |

> **Check coverage and read the same version.** Substitute a stored partition. Compare `partition.revision` across the two responses and repeat the check if it changed. When `complete=false`, inspect `missing`, `unexpected` and `status` before using the session.

```bash
finance-mcp tushare_coverage dataset=etf_mins_1min 'partition="20200225"'
finance-mcp tushare_read dataset=etf_mins_1min 'partition="20200225"' limit=2
```

## Instrument identity

### T01 Daily and minute symbols disagree

`daily` · `stk_mins` · `stk_mins_1min` · `stock_basic` · `namechange`

On 2016-10-14, daily data uses `601360.SH` while minutes use `601313.SH`. On 2025-02-14, the daily table contains both `302132.SZ` and `300114.SZ`. Joining only on today's code can lose or double-count trades.

**Check** the effective dates, both quotes and the minute symbol. Apply the mapping to the expected roster and retain the original `ts_code`. A matching name or price alone cannot establish identity. See the [dated mappings](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py).

### T02 Fund conversions, share classes and code variants

`fund_daily` · `etf_basic` · `etf_mins` · `etf_mins_1min`

A conversion can remove a historical listing from the current roster. Samples from 2015-09-30 through 2025-07-07 include `184801.SZ`. On 2024-01-30, daily symbol `1610221.SZ` maps to minute symbol `161022.SZ`. Separately, `150043.SZ` traded before the A shares listed.

**Check** listing dates, quotes and volume. Limit each mapping to verified sessions. Preserve A and B histories independently. Never strip suffixes globally or chain returns across share classes. See [fund minutes](etf.md).

### T03 Money flows contain both old and new codes

`moneyflow` · `daily`

For all 646 flagged dates between 2016-11-29 and 2019-12-13, symbol queries returned both `000043.SZ` and `001914.SZ` with different values. The archive matched the older code.

**Action** Hold the second row until the identity and effective date are clear for this dataset. A mapping verified for minutes cannot establish how to aggregate money flows.

### T04 Exchange suffixes, punctuation and empty symbols

`stk_limit` · `us_daily` · `us_basic` · `hk_fina_indicator` · `us_fina_indicator`

Historical limits contained `900xxx.BJ` where the provider now returns `900xxx.SH`. By contrast, `00013!.HK` and `00013.HK` require separate files. Some US daily rows have null symbols, while the literal ticker `NA` also returns quotes.

**Action** Correct a suffix only if the old key disappeared upstream, the new key is free locally and every other field agrees. Preserve punctuation. Check CSV null parsing and leave unidentified rows unassigned.

### T37 A ticker disappears from the US directory

`us_basic` · `us_tradecal` · `us_daily`

The December 29 comparison found nine withdrawals. Six replacements had the same name, including five with no listing date. On December 28, HOWL and AMBX, and SVAQ and EIGQ, each shared open, high, low, close, previous close, volume and turnover. PULM closed at 1.38 on December 24 and MTXL reported 1.38 as its previous close on the next US session, December 28. A matching previous close is weaker evidence than a matching full quote.

**Check** `symbol_changes` for candidate pairs and the supporting daily revisions. Require a unique candidate of the same class with the same listing date. Two undated listings need identical names. A dated listing with a different name also needs matching quotes or consecutive-session price continuity. The collector preserves both raw symbols, leaves the delisting date untouched and reports `retained_keys`. Never join price histories or infer a return from this signal.

## Minutes and auctions

### T05 A valid file can still miss a security

`stk_mins` · `stk_mins_1min` · `etf_mins` · `etf_mins_1min`

A roster change leaves the old checksum intact. The ETF file for 2020-02-25 was readable, yet coverage flagged `184801.SZ`. Stored `missing` metadata can be absent or stale.

**Check** the current full-session roster with `tushare_coverage`. For 1, 5 and 15 minutes require 241, 49 and 17 distinct slots respectively, including 09:30. One duplicate can hide a missing slot. A separate parameterized query cannot prove full-market coverage. See [storage](storage.md).

### T06 All slots present, volume still differs

`daily` · `fund_daily` · `stk_mins` · `etf_mins`

On 2009-01-05, the 49 five-minute bars of `600849.SH` total 4,245,300 shares. The corresponding `601607.SH` daily record has 42,452.76 lots, or 4,245,276 shares. The difference is 24 shares. For `184801.SZ` on 2020-02-25, the difference is 1,100 units.

**Testing for rounding** On 2009-10-19, `600849.SH` traded at a single price of CNY 14.74. Divide cumulative turnover in yuan by 14.74, round to the nearest share, then round to the nearest hundred shares. This reproduces the cumulative volumes at all 241, 49 and 17 timestamps in the original 1, 5 and 15 minute series. The daily record shows 864,176 shares and the bars total 864,200. The last one-minute bar has zero volume and turnover. Subtracting 24 shares would make its volume negative. On 2009-10-16 the same stock retained the exact daily total of 857,542 shares at the close. Use this check only for sessions with a single trade price. Keep estimates separate from reported volumes.

**Action** For mappings with volume checks, compare the daily lots multiplied by 100 with the sum in shares or units. Precision could explain some small differences, but the cause remains uncertain. Avoid a blanket tolerance, changing the last bar or synthesizing another frequency.

### T33 A daily quote can stop before the closing interval

`fund_daily` · `etf_mins` · `etf_mins_1min`

For `184801.SZ` on 2020-02-25 the daily record shows 27,000 units, CNY 2,479,257 and a close of 91.936. The 14:45 cumulative volume and close match, with CNY 0.50 more turnover. Another 1,100 units and CNY 101,033.40 traded in the final 15 minutes. The 1-, 5-, 15-, 30- and 60-minute intervals reconcile to 28,100 units and CNY 2,580,290.90 at 15:00. The close of 91.816 matches the next session’s previous close. All five frequencies share a provider, leaving the cause unconfirmed.

**Replay** Keep the original daily record. Only apply 28,100 units to this symbol and date when the daily prices, volume, turnover and next previous close match. Each archived frequency must pass its exact grid and both 14:45 and 15:00 cumulative volume, turnover and close checks. Inspect both daily revisions and the difference in `volume_exceptions`. Changed daily evidence restores ordinary validation. Reject inconsistent minute evidence and retain the audit warning. Preserve the final 15 minutes.

### T34 Fund daily data can end before the final interval

`fund_daily` · `etf_mins` · `etf_mins_1min`

On 2020-02-25 the daily values for `160726.SZ`, `166024.SZ`, `166025.SZ` and `169106.SZ` match 14:48. All four final closes match the next previous close. Five native frequencies agree on interval volumes, with turnover differences up to CNY 0.01. Limit this exception to these symbols, date and [verified native rows](storage.md), totaling 1,228 bars across the three archived frequencies. On 2016-01-22 `184801.SZ` has a shortfall of 200 units and fails this test.

After the repair, all three frequencies covered 582 funds on 2020-02-25. The 1-, 5- and 15-minute files gained 964, 196 and 68 rows respectively. All 177,446 existing rows matched exactly. For 205 Shenzhen funds, including T33, daily volume was below the minute total. Five more had equal volumes and different closes. Of these 210 funds (36.08% of that day's minute roster), 167 had different closing prices. Checks on adjacent fund sessions and same-day Shanghai and Shenzhen stocks did not reproduce the volume discrepancy.

**Timing** For 129 funds the daily volume, close and turnover matched cumulative figures at 14:48. Another 35 matched at 14:49. Allow CNY 1 for the daily turnover comparison. Several timestamps may match during inactive intervals. For 43 others the volume fell between those points and the turnover on each side of the split was consistent with the bar’s price range. Three failed this turnover check. The evidence suggests an intraday snapshot but cannot establish the provider’s exact cutoff.

**Use** Separate reference close and volume fields require matching 1-, 5- and 15-minute interval volumes, equal closing prices and a match to the first subsequent previous close. All 210 passed this check. Four further funds had minute turnover warnings. The view gives turnover references for 203 funds and leaves them null for the other seven. Daily changes and percentage changes can also lag revisions. Check the [fund review view](storage.md) and preserve original fields. Later evidence is for retrospective checks only.

**Interval repair** Exact comparisons found 421 volume discrepancies in the old 15-minute partition. Routine thresholds flagged only 104 of those bars. After checking native 1-, 5-, 15-, 30- and 60-minute records, the repair changed 1,026 corroborated bars for 133 funds. Original 1-minute, 5-minute and daily records stayed unchanged. See the [replay steps](storage.md).

### T07 Daily data without usable minutes

`fund_daily` · `etf_mins_1min` · `stk_mins_1min`

On 2015-01-05, `159001.SZ` had a daily quote and an empty one-minute response for the full session. On 2014-12-22, `600062.SH` returned 241 bars, yet the 09:34 close was below that bar's low.

On 2015-06-02, both `502000.SH` and `502048.SH` had daily quotes with positive volume. Requests for 1, 5 and 15 minute bars returned no rows. The variant `5020001.SH` also returned no daily quote or minute bars that day. An empty response alone cannot establish a suspension or justify removing either fund from the expected roster.

**Action** Query one symbol and verify timezone, frequency, pagination and bounds. Track empty responses, slot errors and invalid prices separately. Publish only after the original bars pass validation.

### T08 Live recovery and historical bars serve different purposes

`rt_k` · `rt_min` · `rt_min_daily` · `rt_etf_k` · `rt_etf_min` · `rt_etf_min_daily`

A retry of a live snapshot can return a later minute. Fetching a full day for every instrument consumes many requests.

**Action** Pin the session roster, save each snapshot and group gaps by instrument. Use `view=combined` for recovered bars. Zero volume counts as received. Use `view=traded` for symbols with trades through that time. Check historical bars separately after the close. See [live recovery](realtime.md).

### T39 A new listing can appear on two status pages

`stock_basic` · `rt_min` · `rt_min_daily` · `stk_premarket` · `stk_auction`

On 2026-12-31 the 09:10 directory contained both `L` and `UN` for each of `301698.SZ` and `920316.BJ`. Both pairs had the same listing date and matching identities. The 09:00 preflight had passed. Rejecting the entire directory at the open prevented both live requests and recovery. Repeating that check every minute could not help while the directory stayed unchanged.

**Action** Preserve both source rows. For the [daily roster](realtime.md), premarket checks and auction classification, count a verified pair once as listed from its listing date. Only `301698.SZ` belongs to the Shanghai and Shenzhen live feed. Inspect `listing_conflicts` separately from missing quotes. After a late start, verify `view=combined` for 09:30 as well as the latest window. Recovery cannot reconstruct the original arrival time.

### T40 An ETF can carry L before its first trading day

`etf_basic` · `rt_etf_min` · `rt_etf_min_daily` · `etf_auction` · `fund_daily` · `etf_mins_1min` · `etf_mins`

Seven retained [ETF directory](https://tushare.pro/document/2?doc_id=385) versions through 2026-12-31 showed nine transitions from pending (`P`) to listed (`L`). All nine still lacked a listing date at that transition. No single version contained duplicate codes. Of the 2,199 rows marked `L` on December 31, 28 had no listing date and four were dated in January. The live roster included 2,167 funds, including new listings `158092.SZ` and `158102.SZ`.

**Action** Check the listing date on the `L` row. A setup date does not establish when trading begins. If two status pages overlap, use the [live rules](realtime.md) and retain both rows. Only the disputed code is withheld when the fund identity or dates disagree. Check [historical coverage](etf.md) against dated quotes independently.

### T28 Live and historical bars can allocate the same daily volume to different minutes

`rt_min` · `rt_etf_min` · `stk_mins_1min` · `etf_mins_1min` · `stk_mins` · `etf_mins`

On 2026-12-22, both series for `600567.SH` totaled 505,614,474 shares. At 09:45 the live bar showed 25,464,600 shares and the historical bar showed 36,348,800. Replaying a volume signal with the later historical series could change the result.

Match the original symbol and minute. Count a symbol once per session if any bar differs in volume. All volume differences on these two days involved Shanghai symbols. Some Shenzhen symbols differed in other fields.

| Session | Stocks with differences / matched | Funds with differences / matched | Different daily totals |
| --- | ---: | ---: | ---: |
| 2026-12-21 | 761 / 5,215 | 318 / 2,079 | 0 |
| 2026-12-22 | 752 / 5,215 | 318 / 2,090 | 0 |
| Both sessions (symbol-days) | 1,513 / 10,430 (14.51%) | 636 / 4,169 (15.26%) | 0 |

**How large is the difference?** Aggregate each one-minute series into the same intervals, keeping 09:30 separate. For each symbol-day with equal daily totals, halve the sum of absolute bar volume differences. This gives the minimum volume that would need to change intervals to align the two distributions. A decrease in one interval and an increase in another count once. The denominators cover all matched symbols in each asset class across both days, including exact matches.

| Series | Bars with volume differences / all bars | Minimum volume to reallocate | Share of total volume |
| --- | ---: | ---: | ---: |
| Stocks, 1 min | 250,683 / 2,513,630 (9.97%) | 996,874,742 shares | 0.5235% |
| Stocks, 5 min | 51,732 / 511,070 (10.12%) | 246,653,589 shares | 0.1295% |
| Stocks, 15 min | 17,139 / 177,310 (9.67%) | 106,919,346 shares | 0.0561% |
| Funds, 1 min | 34,452 / 1,004,729 (3.43%) | 2,599,536,517 units | 0.6114% |
| Funds, 5 min | 7,616 / 204,281 (3.73%) | 533,999,818 units | 0.1256% |
| Funds, 15 min | 2,680 / 70,873 (3.78%) | 197,148,350 units | 0.0464% |

These lower bounds describe differences in timing. They do not measure missing trades. Among affected symbol-days, the median one-minute difference as a share of each symbol's daily volume was 3.49% for stocks and 4.15% for funds.

Across the 2,149 affected symbol-days, cumulative historical volume never fell below cumulative live volume. The totals matched at both 11:30 and 15:00. This pattern is consistent with some trades falling on opposite sides of a minute boundary. The provider's grouping method remains unconfirmed. Only 331 symbols appeared on both days, so a fixed list would miss cases.

**Action** Replay intraday decisions with the live version available at the time. Use native historical bars at the requested frequency for end-of-day research. Keep each source, availability time and revision separate. Compare cumulative differences. Avoid shifting the entire series, adjusting the last bar or overwriting either source. See [minute-by-minute reconciliation](realtime.md#comparing-live-and-historical-bars).

### T09 Missing auction quotes

`stk_auction` · `etf_auction` · `suspend_d` · `stock_basic` · `etf_basic`

On 2026-12-21, cross-checking both tables recovered 25 ETFs. The [halt notice](https://www.guosen.com.cn/gs/edu/rights_protection.html?id=000100010001000100020006&parentid=00010001000100010002) listed all eight missing funds. Trading resumed at 10:30 and positive volume first appeared at 10:31. All six missing stocks were on the suspension list.

On 2026-12-22 the nine funds absent from both tables included [eight ETFs](https://cj.sina.com.cn/articles/view/5993531560/1653e08a801901r63y) and [501225.SH](https://fund.eastmoney.com/gonggao/016667%2CAN202612211832954157.html). All announced trading halts until 10:30. All first showed positive volume at 10:31. The similarly halted `159577.SZ` had a row with zero volume and a null price. Distinguish a missing row from zero volume.

**Action** Use `view=classified`, then compare the session roster, suspensions and first trades. Keep unclassified rows and conflicting quotes. Never substitute the first trade for the auction price.

### T21 Some Shanghai 15-minute volumes are about 100 times too high

`stk_mins` · `stk_mins_1min` · `daily` · `etf_mins` · `etf_mins_1min` · `fund_daily`

On 2024-06-14 the archive held all 17 bars for `601328.SH`, totaling 55,935,150,200 shares. Dividing by 100 gives 559,351,502 shares, still nine too many. The daily quote of 5,593,514.93 lots represents **559,351,493 shares**. Keep 09:30 separate and group the remaining 1-minute and 5-minute bars by the ending time of each interval. Both streams agreed in every interval. A fresh native 15-minute query on 2026-12-22 matched them. Dividing by 100 would have miscounted 991 bars across the seven sessions.

**Action** The [check](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py) covers April 3, 19, 26 and 30, May 24 and 31, and June 14 of 2024. It applies to Shanghai stocks and Shanghai funds with prefixes `51`, `56` or `58`. Downloads, checkpoint reuse and coverage checks require the 15-minute sum to equal daily lots times 100 for the same symbol. Coverage lists mismatches in `missing`. A failed retry preserves the previous file. For an archival repair, verify fresh native bars interval by interval and review turnover separately. Avoid blanket scaling or synthesizing bars.

```bash
finance-mcp tushare_coverage dataset=stk_mins_15min 'partition="20240614"'
finance-mcp tushare_coverage dataset=etf_mins_15min 'partition="20240614"'
```

### T22 A fresh query can lose recorded trades

`stk_mins` · `stk_mins_1min` · `daily`

On 2015-03-05, `000001.SZ` had all 241 one-minute bars but zero volume after 14:30. The archived 15-minute bars totaled 82,860,485 shares, matching the daily quote. New 1-minute, 5-minute and 15-minute queries on 2026-12-22 each returned just 70,922,503 shares.

**Action** Compare timestamps, last positive volume, session totals and the previous revision. Several frequencies may share a gap. Retain the version supported by the daily total and flag finer gaps separately. Never allocate a 15-minute bar across 15 minutes.

**Check how the close was defined.** On 2015-06-16 the last native bar for `600007.SH` closed at 19.88 at all three frequencies. The daily close and the older 15-minute archive both showed 19.89. [SSE trading rule 4.1.3 in effect at the time](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20150912_3988782.shtml) used a volume-weighted price over the minute ending at the last trade. A fixed clock interval may cover different trades. Preserve both observations and avoid overwriting the last bar with the daily close. See the [historical minute replay procedure](storage.md).

### T25 Turnover can agree across minute frequencies and still differ from the daily quote

`stk_mins` · `etf_mins` · `daily` · `fund_daily`

On 2010-05-06 the daily turnover of `002399.SZ` was CNY 3,979,548,110.20 after conversion from thousands of yuan. The fresh native 15-minute bars totaled CNY 3,979,548,160, exactly matching the separate 1-minute and 5-minute totals. Converting the daily value in yuan to single precision and reading it back reproduces the CNY 49.80 difference. This is consistent with a precision effect. The provider's internal representation remains unknown.

**Action** The 2026-12-23 review checked price, volume and turnover in each interval before comparing daily totals in decimal arithmetic. Multiply daily turnover by 1,000 and check its precision in yuan, whole units for Shanghai and tenths for Shenzhen in this sample. When every 1-minute amount was a whole yuan value, the minute total had to equal the single-precision conversion exactly or differ from the original daily amount by at most CNY 0.50. For fractional minute amounts the limits were CNY 0.50 in Shanghai and CNY 0.05 in Shenzhen. Another 182 symbol-days fell outside these checks and kept their old values. Preserve native amounts and log the actual differences. These checks only support [replay of this batch](storage.md). Routine downloads have no such tolerance.

### T26 Daily totals can hide inconsistent prices, volumes and turnover within a bar

`stk_mins_1min` · `etf_mins_1min` · `daily` · `fund_daily`

On 2009-01-06, all three minute series for `600849.SH` matched daily turnover. At 14:22 the one-minute low was CNY 7.69 and volume was 98,700 shares. Even at the low, turnover would be at least CNY 759,003. The API returned CNY 757,140, a shortfall of CNY 1,863. A cumulative volume error of 50 shares at each end of the minute cannot explain the gap.

**Check** units first, then test `low × vol ≤ amount ≤ high × vol` for each bar with trades. Record positive turnover at zero volume, amount precision and the size of any discrepancy separately. On 2014-09-16, converting daily volume and turnover to single precision reproduced both minute totals for `184699.SZ` and `184701.SZ`. Individual bars still raised questions. Preserve reported values and avoid assigning a daily discrepancy to a particular bar.

### T29 Aggregation can hide turnover outside the price range

`rt_min` · `rt_min_daily` · `rt_etf_min` · `rt_etf_min_daily` · `stk_mins_1min` · `etf_mins_1min` · `stk_mins` · `etf_mins`

By 14:19 Beijing time on 2026-12-23, three live bars met the screening criteria below. The same-day minute endpoints returned identical OHLC, volume and turnover for all three. At 11:02, `600107.SH` traded at a single reported price of CNY 4.10. Multiplying by 96,600 shares gives CNY 396,060, which exceeds reported turnover by CNY 4,722.

| Symbol | Minute | Amount implied by low, high and volume (CNY) | Reported amount (CNY) |
| --- | --- | ---: | ---: |
| 600107.SH | 11:02 | 396,060.00 | 391,338.00 |
| 688066.SH | 11:26 | 9,286.20 | 9,181.00 |
| 159383.SZ | 13:01 | 3,169,003.50 to 3,175,022.50 | 3,211,008.00 |

**Check one-minute bars first.** Use shares or units and yuan. For positive volume and turnover, calculate `max(low × vol − amount, amount − high × vol, 0)`. This review prioritized deviations exceeding both CNY 100 and 1% of the bar's turnover. These thresholds guide triage only. Download validation is unchanged. Track missing values and cases with only one of volume and turnover equal to zero separately.

Across 16 sessions from December 1 through 22, 2026, the screen flagged 90 of 23,540,762 historical one-minute bars with positive volume and turnover (about 3.82 per million). The 67 stock bars and 23 fund bars spanned 69 symbols. Two additional fund bars with one unit traded and zero turnover were tracked separately. Fresh queries by original symbol and date reproduced all six fields for all 90.

The enclosing native 5-minute and 15-minute bars matched the sums of volume and turnover. Of the 90 flagged bars, 16 (17.78%) still triggered the screen at five minutes and four (4.44%) at fifteen minutes. Longer windows can widen the price range or dilute the relative deviation. Both exchanges had cases, so the Shanghai pattern in T28 cannot explain them all.

**Action** Retain original values, bounds, deviations and both observation times. Isolate flagged records when deriving average prices or simulating fills, report exclusions and carry the flags into aggregates. A repeat response confirms reproducibility without identifying which field is wrong. Avoid clipping turnover or replacing a short bar with a longer one. See [reconciliation steps](realtime.md#comparing-live-and-historical-bars).

On 2026-12-23 historical minutes had 112 warnings in 2,242,328 rows (0.00499%). Archived live minutes had 101 in 1,773,519 (0.00569%). Both flagged 97 one-minute bars. High, low, volume and turnover matched for 85. Across 92 historical symbol-frequency groups, the largest absolute daily turnover difference was CNY 0.027. Clipping each flagged amount to the nearest price boundary moved all 92 groups away from daily totals. Preserve the warnings and filter before using average prices as needed.

### T30 A full grid can hide volume shifted to the afternoon

`stk_mins` · `stk_mins_1min` · `daily`

On 2017-03-30, all 1,773 Shenzhen stocks in the old archive had complete 15-minute grids but zero volume at 10:45, 11:00, 11:15 and 11:30. Both shorter frequencies showed trades in that window for 1,771 stocks (99.89%). Including the shortfall at 10:30, the five bars were short by 5,656,025,328 shares in total. The 13:15 bar had 5,656,025,335 excess shares. The two sides differed by only seven shares, masking a false afternoon surge.

**Action** Keep 09:30 separate and group by end time within each session. Check consecutive zeros followed by a spike against native 15-minute responses, shorter bars and daily data. For 26 stocks, 95 zero bars regained volume, including 90 in those four intervals. Seven turnover sums matched exactly. The other 19 exceeded daily turnover by less than one yuan each. Preserve native cents. Retain the old records for 1,699 stocks with shorter-bar turnover flags inside proposed changes and 46 with other price or turnover questions. In samples from 2016-01-25 and 2016-06-20, refreshing all five frequencies would have erased previously recorded trades. Avoid full-day replacement.

### T31 Check missing closing volume separately from excess closing turnover

`stk_mins` · `etf_mins` · `daily` · `fund_daily`

| Example | Old 15:00 bar | Native check and correction |
| --- | --- | --- |
| 2009-07-02, `000409.SZ` | 50,600 shares and CNY 389,620, exactly the sum from 14:46 through 14:59 | Change only closing volume and turnover to 141,000 shares and CNY 1,085,700. Never add the last minute mechanically across symbols. |
| 2013-11-07, `600152.SH` | Daily volume matched, closing turnover was CNY 538,319,600 | Change only closing turnover to CNY 1,350,029. Preserve prices and volume. |

**Action** Check both intervals and daily totals. In the second batch, eight stocks and one ETF had unchanged closing OHLC and volume. Replacing only closing turnover reconciled each daily total exactly. Retain price discrepancies elsewhere and shorter-bar turnover flags. Agreement across five frequencies from one provider cannot independently verify individual trades. See [field-level replay](storage.md).

### T27 Check securities already in staging when filling gaps

`etf_mins` · `etf_mins_1min` · `fund_daily`

Across 577 unpublished partitions, 627 existing symbol, date and frequency combinations in 17 partitions differed from daily volume by both more than 50 shares or units and more than 1%. A fresh query returned 606 unchanged results, 4 empty responses and 17 native 15-minute series matching daily volume. Seven passed comparisons across intervals and frequencies. Six of these still showed the issue in T26 at shorter intervals.

**Local trial** For `159939.SZ` on 2015-06-02, a copy received only the volume and turnover from fresh 15-minute bars at 09:30, 09:45, 13:15 and 13:30. Prices stayed unchanged. Volume rose from 5,453,400 to 7,948,300 units and turnover reached CNY 19,695,887.40. Both matched the daily record. The rollback check passed. Even after adding `160123.SZ`, the two funds in T07 were missing, so the partition remained unpublished. Follow the [replay procedure](storage.md) to track edits and additions separately, then check the entire roster again.

### T32 Turnover in all-zero windows

`rt_min` · `rt_etf_min` · `fund_daily`

On 2026-12-23, both the stock and ETF windows at 14:59 had zero turnover throughout. A data frame can infer an integer column from these values. The [partition writer](storage.md) stores `amount` as `Float64` in every window so all 241 windows per market stack directly.

A separate false alarm concerned volume. On 2026-12-22, daily volume for `588170.SH` was 168,666,721.80 lots, or 16,866,672,180 units. Binary floating-point multiplication by 100 added about 0.000002 units. The audit converts lots from decimal text before comparison and still detects a real one-unit discrepancy.

### T36 One bad fund can hold back other symbols

`fund_daily` · `etf_basic` · `etf_mins_1min` · `etf_mins`

On 2026-12-30, 17 published date/frequency partitions lacked 106 symbol groups. Retrying each symbol independently recovered 74 groups that had shared a batch with a failure. The 2027-01-01 recheck added 12 more under T34. Across the remaining 14 partitions, 17 groups failed the volume check and three returned no data for `184688.SZ` on 2013-02-08.

Complete timestamps alone cannot prove coverage. On 2015-03-05, `164810.SZ` had 241 one-minute bars with zero total volume against 400 units on the daily reference. On 2012-09-24, `184688.SZ` had 2,160,500 units in minute bars against 2,160,486 daily. Keep both gaps open. A blanket tolerance would hide the second discrepancy.

**Check** each symbol's full grid, valid values and daily volume in units. For an existing partition, add only whole verified symbols, keep the prior rows and types, and record the predecessor and added codes in `repair`. Inspect `missing` and check coverage again. A retry requests only the remaining gaps. If no symbol passes, the current file stays in place.

Of 3,602 entirely unpublished partitions, 3,157 predate the archive window. The remaining 445 included 177 one-minute, 179 five-minute and 89 fifteen-minute partitions. The December 29 probe found 393 empty responses, four with missing symbols and 48 grid or volume failures. Follow the [scheduled rechecks](schedule.md). A first publication needs every expected symbol. Live rosters stay fixed.

## Fields and versions

### T23 A premarket check can pass while resumed and newly listed stocks are missing

`stk_premarket` · `stock_basic` · `suspend_d` · `stk_auction` · `rt_min`

On 2026-12-23, `tushare_coverage` returned `complete=true` for `stk_premarket`. Two stocks resuming trading, `301073.SZ` and `603360.SH`, and a new listing, `301639.SZ`, traded at auction and at 09:30. Both full-day and individual premarket requests missed all three rows. The raw partition check does not check every expected stock and field.

**Action** Build the listed roster for that session. Distinguish suspensions, resumptions and first listings. Keep the missing-row flag and check time. Use auction and first trades to confirm trading activity. Never reconstruct an entire premarket row from them. Keep reference values in separate columns with sources and availability times. See [T10](#t10-appending-rows-leaves-old-nulls-in-place).

### T10 Appending rows leaves old nulls in place

`stk_premarket` · `daily` · `stk_limit` · `stk_auction`

On 2024-05-10, 21 premarket rows lacked the previous close and both price limits. Adding missing symbols left those fields empty.

On 2026-12-23, 13 other rows lacked only the previous close. Both individual and full-day requests still returned nulls. The prior session's close matched the auction's previous close on all 13 rows, but the auction table arrived after the premarket snapshot. Backtests must respect the latest availability time of the inputs used. Check the price basis separately on ex-dates.

**Action** Require a value from the premarket endpoint and exact agreement with `daily.pre_close` or the corresponding `stk_limit` price on the same key. Fill only nulls. A later repair cannot establish what was visible before the open.

### T11 Out-of-range closing prices depend on the market

`daily` · `hk_daily` · `hk_daily_adj` · `index_global`

On 2026-12-31, 75 of 2,021 raw Hong Kong rows had only the close outside the range. All matched the factor table and 60 had identical highs and lows. [HKEX closing rules](https://www.hkex.com.hk/Services/Trading/Securities/Overview/Trading-Mechanism?sc_lang=zh-HK) use nominal prices or auctions. Avoid inferring the close from the traded range. See [price checks](storage.md).

Archived lows exceeded the close for `920489.BJ` on 2014-06-18 and 2014-07-28. Both date and symbol queries changed only the low. For `00022.HK` on 2026-12-21, the provider still returned a close above the high.

**Action** Keep the old revision and compare fields on both requests. Flag the Hong Kong case for review without applying mainland minute rules to it. Never infer highs or lows from opening and closing prices.

Global indices can also open outside the reported range. On 2026-07-17, `XIN9` opened at 15,099.69 above a high of 14,970.87. On 2026-11-20, `SPX` closed at 6,910.393 below a low of 6,942.43. Both observations recurred on individual requests. Check each symbol and session, exclude unresolved rows from range calculations and count missing fields separately.

On 2026-12-23 the premarket table and symbol rechecks both missed resumptions `301073.SZ` and `603360.SH`. Auction and daily previous closes agreed at 17.09 and 13.13, respectively, for after-close review only. The next day all 14 null previous closes coincided with share changes. Over 60 sessions, 770 of 805 nulls coincided with share changes (95.65%), 24 were listings and 11 remain unexplained. Check the [premarket quality view](storage.md) and keep later observations out of premarket backtests.

### T24 Positive volume with a zero close

`us_daily` · `us_daily_adj`

Of 973 zero US closes on 2026-12-31, 15 had positive factor-table closes below half a cent. Single-symbol queries for `ANGHW` reproduced zero in both quote tables and 0.0029 in the factor table. Conflicting volumes for `DAVEW` left 14 candidates for separate references. Another 17 positive raw closes differed by over half a cent. For `APXC`, the raw close was 0.54 against 3.18 in the factor table. A matching ticker alone cannot establish identity and price basis.

The raw daily bar for `AACTF` on 2026-12-21 reported volume of 7,727. The adjusted bar for `ANGHW` on 2026-12-22 reported 10,731. Both closes were still zero on individual requests.

**Action** Screen each series separately for `vol > 0` and `close == 0`. Preserve the row and flag its symbol and session. Check both prices in each return. Leave the return missing when either price is suspect. Dropping an intervening row can turn a multi-session return into an apparent daily return. Never infer the close from amount divided by volume.

### T12 Historical values change on a later request

`cyq_perf` · `etf_share_size` · `daily_basic`

For 2026-12-02 the historical price range, holding costs and profit ratios changed. In the ETF sample only names changed on 2026-08-21, while shares and fund size also differed on 2022-04-21.

**Action** Separate new keys, missing fields, same-key revisions and local-only rows. Check units, adjustments and definitions. Record observation times, revision hashes and input rosters. Backtests need the version available at the time.

### T13 Conflicting values under one key

`us_daily` · `us_daily_adj` · `us_adjfactor` · `us_etf_daily`

A fresh request for 2026-12-17 still showed a conflict for `NVVE`. Different values can remain after removing exact duplicates and rows fully subsumed by a more complete original record.

On 2026-12-22, two ETF rows for `SEPQ` agreed on the close but gave previous closes of 24.66 and 24.92. These matched the prior session's zero-volume record and the close one session earlier. Both date and symbol queries returned both rows. Choosing the last session with trades would introduce an unverified assumption.

Refreshing a partition can introduce a new conflict. The US daily archive held one row for `CRIS` on 2026-12-21. Subsequent date and symbol requests both returned two. One had `adj_factor=0` and a null `pb`, the other a null `adj_factor` and `pb=0.11`. Neither row contains all the other's known fields. Keep both originals without synthesizing a third row.

**Action** Default reads reject flagged conflicts. Use `view=unambiguous` to exclude every row under each conflicting key. Coverage remains incomplete. Use `allow_conflicts=true` only for investigation. Never select the first row arbitrarily. See [duplicate handling](storage.md).

### T38 Fiscal years can change for the same periods

`us_fina_indicator`

The LZB response grew from 56 to 57 rows. A join on symbol and period end recovered all 56 earlier periods. Including `report_type` recovered none. For example, the period ending 2026-07-25 moved from `2026/Q1` to `2027/Q1`.

The December 30 recheck found a second change. The notice date for the period ending 2025-10-25 moved from 2025-11-18 to 2026-11-17, the date on the newly added period ending 2026-10-24. All other fields and null positions matched across the 56 earlier periods. A test that shifts fiscal labels alone misses this case.

**Check** the symbol, period end, date type and suffix for every period. Require unique periods, all four suffixes (`Q1`, `Q6`, `Q9`, `FY`) and a uniform one-year shift in either direction. Extra periods must be later. A mixed shift or missing period blocks replacement.

**When a notice date also changes**, allow only one postponement. Exactly one additional filing must share the revised notice date, which must fall on or before the query cutoff. Require the next fiscal year, the same suffix and date type, and a period ending after the original notice and on or before the revised notice. Every other historical field and null position must match. Otherwise keep the previous version. Publish each new source row once and archive the prior table. `fiscal_year_revision.notice_revision` records the affected period, both notice dates and the related new period. For backtests use the version recorded at the time. Never backdate revised values to the earlier notice.

## Publication and coverage

Published US samples from December 15–23, 2026 had 33 conflicting keys, including 32 ETF keys. Symbol queries reproduced them. All 33 shared OHLC prices. Previous closes differed for 24 keys and volume or turnover for 13, with five in both groups. One additional key, `NVVE`, differed in turnover ratio and total market value. Use `view=consensus` for matching fields. Avoid picking whole rows by previous close or averaging disputed volume and turnover. The sample excluded the then unpublished December 23 raw US stock daily partition.

### T14 Different publication dates and delays

`trade_cal` · `margin_detail` · `etf_share_size` · `fina_indicator_vip` · `sw_daily`

The December 18 margin table still lacked one exchange at 08:35 on the next trading day. By 09:05 it covered all three. Financial announcements appeared on Saturday, December 19, while industry bars follow trading sessions.

**Action** Separate trade date, announcement date and receipt time. Check holidays and exchange coverage. A calendar day can have no announcements. The first local observation does not establish a release deadline. See the [schedule](schedule.md).

### T15 Index close without other fields

`index_daily` · `index_dailybasic` · `index_weight` · `index_global`

`000906.SH` had daily prices and weights, yet the indicator response was empty. Early rows for both CSI 300 symbols include close-only observations. Global indices have different latest sessions.

**Action** Check coverage per code and field. Check weights on the latest completed month-end trading session and global indices after each local close. Retain `empty_codes`. Avoid zero fills or carrying values across markets. See [indices](indices.md).

### T16 A listed symbol can have no financial reports

`us_basic` · `hk_basic` · `us_fina_indicator` · `hk_fina_indicator`

The sample returned reports for `AAPL` and `AMD`, but empty responses for `BRK.A` and `BRK.B`. Track symbols with punctuation separately. A single empty response cannot establish why data is unavailable.

**Action** Reconcile the union of the roster and existing filenames. Count successful responses, empty results and failures separately. Keep existing files on empty results. The store retains the previous financial file. Keep separate evidence for point-in-time backtests.

## Cross-table checks

### T35 A shortened daily roster can hide missing minute bars

`daily` · `stk_mins_1min` · `stk_mins` · `us_fina_indicator`

**Reproduction** On a copy of the 2026-12-24 archive, a simulated daily response returned one of 5,573 symbols. Its 241, 49 and 17 timestamps were complete. Checking only timestamps would miss the other symbols. Publication checks preserved the 1,256,333, 255,437 and 88,621 rows of the 1-, 5- and 15-minute partitions respectively. A simulated one-report response for AAPL also left all 67 records intact.

**Action** Inspect `metadata.failures`, check the daily table and roster for the same session, then retry failed frequencies. Compare complete report keys for financial histories. If the provider withdrew records, save the original file, metadata and provider evidence for a separate review. Keep the partition in place during investigation.

### T17 More adjustment factors than quotes

`adj_factor` · `daily` · `fund_adj` · `fund_daily` · `hk_adjfactor` · `hk_daily`

On 2026-12-21, mainland stocks, funds and Hong Kong stocks had 5,575, 2,192 and 2,259 quoted symbols. Their factor tables had 5,583, 2,254 and 2,788. Using every factor row as an expected quote would suggest gaps in all three.

**Action** Define the research universe first. Join by market, session and symbol. Count factors only, prices only and matches separately. Check suspensions and listing periods. Never manufacture raw prices from adjustment factors.

### T18 Tables become available at different times

`stock_st` · `adj_factor` · `bak_basic` · `bak_daily` · `stk_factor`

On 2026-12-21 the first 09:00 poll returned neither the ST list nor stock adjustment factors. At 09:05 they had 195 and 5,583 rows respectively. Backup fundamentals were available at 16:00, while backup daily prices and technical factors first appeared in the 19:00 batch.

**Action** Record the first nonempty, first complete and last revised observations per table. On an early empty result, keep the earlier version and show its date. An empty response cannot establish that there are no ST stocks.

### T19 Index directories, industry versions and membership

`etf_index` · `index_classify` · `index_member_all`

The ETF benchmark directory describes indices. In the Shenwan classification sample, 870 rows across two editions had only 641 distinct `index_code` values. The membership table had 5,891 current records without an `out_date`.

**Action** Retain the classification source `src` and level. Check entry and exit dates and the applicable edition when reconstructing past membership. A current member with no exit date has an open interval. Keep these rows.

### T20 Market calendars and paginated rosters

`trade_cal` · `hk_tradecal` · `us_tradecal` · `us_etf_basic`

The calendars checked here show mainland exchanges open on 2026-12-25 and Hong Kong and US markets closed. The US ETF roster had 6,981 symbols. An earlier single-page query returned only 6,000 rows.

**Action** Check the exchange calendar. A US quote arriving the following Beijing morning still belongs to its US session. Finish pagination and check duplicates across pages and the unique symbol count. Keep US ETFs separate from the equity financial roster.

[More field notes](../field-notes.md) · [Contribute a reproducible case](../../../CONTRIBUTING.md)
