# Tushare schedule

[中文](../../zh/tushare/schedule.md)

To investigate a late partition, choose the market and session first. Compare the candidate request time with the latest successful write in the [workspace](workspace.md).

Times use Beijing time throughout. Marks indicate planned requests. Actual availability depends on the provider and each market’s calendar. Expand a row for the API list.

The stock and ETF live rows show 241 bar times and the 15:05 final check. The [live jobs](realtime.md) also check rosters at 09:00 and run repairs during lunch and at 15:01–15:04.

[Static timeline](../../figure/tushare-en.svg) · [Schedule plugin manifest](../../../finance_mcp/plugins/finance/plugin.yaml)

## Adjust a schedule

Schedules use the [shared quota](limits.md) when `TUSHARE_TOKEN` is set and skip otherwise. Check calendars and listings first. To disable only live stock collection, save this file as `schedule.yaml`. Verify it offline with `finance-mcp config check config=schedule.yaml`. Stop the current service and use `finance-mcp start config=schedule.yaml` to apply it. The other 18 schedules remain enabled.

```yaml
extends:
  - default
schedules:
  tushare_live_cron:
    enabled: false
```

For example, to investigate missing historical minutes, find the 20:30 group. Check `tushare_minutes_cron` below and the daily roster it uses. The live stock switch above only controls intraday collection.

## Read the schedule

Reference tables, month-end weights, industry quotes and announcement data run ten times daily at 08:00, 09:00, 09:10 and hourly from 16:00 to 22:00. On mainland holidays the third check moves to 09:26. Seven evening passes refresh daily tables newest first. At 20:30 the minute job covers two sessions. Parallel jobs share account capacity. Hong Kong financials follow the 22:00 Hong Kong daily batch.

## Switches for the 21 collection groups

All 13 schedules are enabled by default. One job can run several groups, and an evening job can revisit premarket data. Cron expressions supply candidate times. The [schedule code](../../../finance_mcp/plugins/finance/data/tushare/collection/schedule.py) filters these by session and time zone. If you enable only evening jobs, load calendars and listings first.

| Job in the plugin manifest | Coverage |
| --- | --- |
| `tushare_reference_cron` | Mainland reference, month-end weights and repeat observations |
| `tushare_open_cron` | Five same-day stock datasets plus the previous session’s `margin_detail` at 08:35 and 09:05 and a missing prior-session ETF share check at 09:15 |
| `tushare_auction_cron` | Stock and ETF opening auctions |
| `tushare_daily_cron` | Stock and ETF daily tables, including premarket and auction rechecks |
| `tushare_minutes_cron` | Stock and ETF historical minutes for two sessions |
| `tushare_hk_reference_cron` | Hong Kong reference |
| `tushare_hk_daily_cron` | Hong Kong daily tables, then financials in the 22:00 batch |
| `tushare_us_reference_cron` | US reference |
| `tushare_us_daily_cron` | US daily tables and the combined 15:10 catch-up |
| `tushare_us_financial_cron` | US financials |
| `tushare_global_cron` | Global indices |
| `tushare_live_cron` | Stock minutes and repairs |
| `tushare_etf_cron` | ETF minutes and repairs |

### Late publications and retries

- On mainland holidays and weekends, the 16:00 pass checks only missing `margin_detail` and `etf_share_size` for the last trading session. Skip existing files. Margin data requires Shanghai, Shenzhen and Beijing. ETF shares require Shanghai and Shenzhen. Both require unique symbols.
- A `pending` result publishes nothing. See `reason` and `retry_at` for the next scheduled check. A first empty factor response gets the existing five-minute recheck. Compare against published factor codes and available same-day premarket symbols. Empty or missing codes at 09:25 trigger an error.
- ETF shares require both mainland exchanges and unique codes. At 09:15 only a missing prior session is queried. The next check is at 16:00. US raw daily quotes follow the US trading date. The final check is at 15:10 on mainland trading days and six hours after the regular US close on mainland holidays. A missed deadline, empty response for a published date or upstream error raises a failure and preserves the prior version.
- A shifted global index page boundary discards that symbol’s partial response. Restart at page one after two seconds, then after four seconds at most once more. Shared quotas and protected hours still apply. A failed batch retains the previous table.

### Fund roster changes and historical gaps

The 20:30 minute job first refreshes two sessions. It checks the archived `fund_daily` roster on its initial scan and revisits affected sessions when `etf_basic` grows. Conversions can reset listing dates, so use dated quotes and symbol rules. For published partitions, `.pending` keeps only unresolved frequencies after a roster repair. Each retry recomputes missing symbols. Whole symbols passing the grid and daily volume checks can be added independently. The original live roster and quotes stay unchanged.

For entirely missing ETF partitions the job reserves up to six date/frequency pairs per trading day, after the rolling window and pending work. Start in the first published year for each frequency, no earlier than 2010 for one-minute and 2009 for five- and fifteen-minute data. Stop at the last published session outside the current refresh. Skip pending jobs and existing files. Check untried pairs first, then the oldest attempts after at least seven calendar days. Each request waits at least one second and follows shared quotas and protected hours. First publication requires the full grid and daily volume checks for every symbol.

For repeated repairs of published ETF partitions, identical failures with no progress increase the minimum retry interval to 1, 2, 4 and then 7 calendar days. Partial success retains only outstanding work. Sample at most one unpublished historical stock partition per trading day, prioritizing dated aliases within a single page. Check `history_backfill.stock_samples` for absent quotes, invalid grids or prices, and daily volume differences. Samples are never published or counted as completed repairs.

`history_backfill` in job metadata and the daily audit separates completed, partial and failed historical work. Inspect `issues` for remaining symbols and errors. Historical issues trigger audit review. A current download failure still fails the job. A successful close job alone cannot certify historical coverage.

Run this command to check symbol coverage across the fund daily archive. Use the post-close audit for individual bars.

```sh
python -m finance_mcp.plugins.finance.data.tushare.audit.cli --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit --fund-gaps
```

Inspect `fund-gaps.json` for missing symbols per frequency, unpublished partitions, unverified dates and traded codes outside the original live roster. Findings return exit code 2. The command makes no provider requests and leaves the queue untouched.

## Read-only post-close audit

The example assumes the system cron uses Shanghai time. Convert the schedule if it runs in another time zone. Check the installed arguments with `python -m finance_mcp.plugins.finance.data.tushare.audit.cli --help`.

Schedule the [audit](../../../finance_mcp/plugins/finance/data/tushare/audit/cli.py) with system cron at 22:40 Beijing time every day. Saturday covers the US Friday session. Supply absolute paths for the installed Python, quote root and report directory. Check the data mount first. Keep reports outside the quote root and restrict access to operators. The audit reads local data, makes no provider requests, changes no quotes and starts no repairs.

```cron
40 22 * * * /srv/finance/.finance-mcp/current/bin/python -m finance_mcp.plugins.finance.data.tushare.audit.cli --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit --full
```

The default checks historical stock and ETF minutes in Shanghai and Shenzhen. With `--full`, the two calendars operate independently. A run with no eligible sessions records `closed`. If one calendar is missing, the other market still runs.

| Report | Coverage |
| --- | --- |
| `YYYYMMDD.json` | On mainland trading days, check six historical partitions per day at 1, 5 and 15 minutes for the current and previous sessions |
| `premarket/YYYYMMDD.json` | For both sessions, check missing symbols and invalid prices against listings, halts, resumptions, auctions, 09:30 bars and daily trades. Identify new listings and resumptions separately |
| `live/YYYYMMDD.json` | For both sessions, use repairs only where the feed has gaps. Check all 241 slots per symbol on the capture roster, timestamps, turnover and daily volume. Record the amount type of each file |
| `hk/YYYYMMDD.json` | On Hong Kong trading days, inspect raw and adjusted daily quotes for two sessions. Separate closing advisories from warnings requiring review |
| `us/YYYYMMDD.json` | When yesterday in Beijing was a US session, check the last seven US sessions in `us_daily`, `us_etf_daily`, `us_daily_adj` and `us_adjfactor`. Separate conflicting values, complementary nulls and exact duplicates by record key. Retain the differing fields and raw values without picking a row |

`live_coverage` records absent raw windows, raw rows, actual repairs and remaining gaps. A missing 09:30 source fully covered by repairs on the frozen roster produces a `recovered_open` advisory. Those observations were unavailable before the open. Daily `fund_roster` compares the current directory and traded funds with the frozen rosters over seven mainland sessions. It counts symbol-days and leaves rosters intact. See `price_quality` for Hong Kong and US warnings, cross-table differences and references.

Check the time and status in `latest.json`. Each run keeps reports and a `summary.json` under `runs/<run>/`. Within a check and date, the first observation is `new` and subsequent observations are `ongoing`. See `added_fields` and `removed_fields` for changes to conflicting fields on a US record key. An issue counts as `resolved` only when absent on a complete recheck. Incomplete checks carry unseen issues as `unverified`. If a previously disputed US key disappears altogether, `us_missing_key` keeps the original issue open. The `outstanding.json` index retains open reports even after the date leaves the window.

Append `--day 20170330` to recheck that session. With `--full` this includes the same US date if open. A single-date run updates its reports, history and outstanding index while preserving the scheduled `latest.json`. Only a completed check without flags returns `ok`.

- `incomplete` exits with code 2. Investigate calendar and reference failures, pending downloads, changing revisions, missing symbols, duplicate or missing timestamps, invalid prices and strict volume checks. Historical roster rules apply to Shanghai and Shenzhen stocks and ETFs. Each symbol needs 241, 49 and 17 unique slots. Gaps and turnover warnings can coexist.
- Scheduled `--full` audits read the day's `.observations`. `us_refreshes` lists unresolved US directory and filing failures, carried-forward rows, possible symbol changes and fiscal year revisions. Failures set `incomplete`. Other findings set `review`. Explicit date checks skip the log review.
- For turnover, use [T29](pitfalls.md#t29-aggregation-can-hide-turnover-outside-the-price-range). Flag a zero in only one of volume and turnover, deviations above both CNY 100 and 1% of the bar's turnover, or deviations above CNY 10,000. Tag deviations above CNY 1 million separately. Reasons may overlap. Each affected bar contributes one turnover warning. Investigate these warnings without inferring replacement values from other frequencies.
- `turnover_summary` lists counts, percentage, symbols and direction. `implied_price` is turnover divided by volume, null at zero volume. When the daily symbol matches, `session_volume_delta` and `session_amount_delta` give minute totals minus reported daily values in shares or units and CNY. Full audits compare one-minute warnings by market, symbol and timestamp in `turnover_overlap`. The `same_values` count requires equal high, low, volume and turnover. An incomplete check on either side disables the comparison.
- `feed_comparison` joins historical and live one-minute bars by literal symbol and Beijing timestamp. Only symbols with all 241 slots in both feeds count. `different_rows` counts differences per field without changing either feed. A daily volume difference above 0.000001 shares or units, or a turnover difference above one cent, produces `feed_daily_totals` with historical minus live deltas. If a partition changes during the check, the report omits comparisons for the affected feed.
