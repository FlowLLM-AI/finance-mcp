# Tushare schedule

[中文](../../zh/tushare/schedule.md)

To investigate a late partition, choose the market and session first. Compare the candidate request time with the latest successful write in the [workspace](workspace.md).

Times use Beijing time throughout. Marks indicate planned requests. Actual availability depends on the provider and each market’s calendar. Expand a row for the API list.

The stock and ETF live rows show 241 bar times and the 15:05 final check. The [live jobs](realtime.md) also check rosters at 09:00 and run repairs during lunch and at 15:01–15:04.

[Static timeline](../../figure/tushare-en.svg) · [Schedule preset](../../../finance_mcp/builtin/config/tushare.yaml) · [Shared quota](limits.md)

## Adjust a schedule

Schedules use provider quota when `TUSHARE_TOKEN` is set and skip otherwise. Check calendars and listings first. Merge this override into your workspace configuration and restart to disable only live stock collection.

```yaml
jobs:
  tushare_live_cron:
    enabled: false
```

## Read the schedule

Reference tables, month-end weights, industry quotes and announcement data run ten times daily at 08:00, 09:00, 09:10 and hourly from 16:00 to 22:00. On mainland holidays the third check moves to 09:26. Seven evening passes refresh daily tables newest first. At 20:30 the minute job covers two sessions. Parallel jobs share account capacity. Hong Kong financials follow the 22:00 Hong Kong daily batch.

## Switches for the 20 collection groups

All 13 schedules are enabled by default. One job can run several groups, and an evening job can revisit premarket data. Cron expressions supply candidate times. The [schedule code](../../../finance_mcp/steps/tushare/schedule.py) filters these by session and time zone. If you enable only evening jobs, load calendars and listings first.

| Job in the preset | Coverage |
| --- | --- |
| `tushare_reference_cron` | Mainland reference, month-end weights and repeat observations |
| `tushare_open_cron` | Five same-day stock datasets plus the previous session’s `margin_detail` at 08:35 and 09:05 |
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

## Read-only post-close audit

Use a separate system cron entry on the server. This example assumes Beijing time and runs at 22:40 on weekdays, after the 20:30 minute download and 22:00 daily refresh. Substitute absolute paths for the installed Python, quote root and report directory. Check the data mount first. Keep the reports outside the quote root and restrict access to operators.

```cron
40 22 * * 1-5 /srv/finance/.finance-mcp/current/bin/python -m finance_mcp.steps.tushare.audit --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit
```

The [audit](../../../finance_mcp/steps/tushare/audit.py) uses the local calendar. On open days it checks the current and previous sessions. Holidays record `closed`. Append `--day 20170330` to recheck just that date and update only its report. The audit makes no provider requests, consumes no download quota, changes no quotes and starts no repairs.

- Check the run time and session statuses in `latest.json`. Read `issues`, row counts, roster mappings and input revisions in `YYYYMMDD.json`. Each date retains its most recent report. Only a completed check without flags returns `ok`.
- `incomplete` exits with code 2. Investigate calendar and reference failures, pending downloads, changing revisions, missing symbols, duplicate or missing timestamps, invalid prices and strict volume checks. Historical roster rules apply to Shanghai and Shenzhen stocks and ETFs. Each symbol needs 241, 49 and 17 unique slots. Gaps and turnover warnings can coexist.
- `review` indicates numerical warnings. Multiply daily lots by 100. Ordinary volume differences must exceed both 50 shares or units and 1% of daily volume. Compare 1 vs 5, 1 vs 15 and 5 vs 15 minutes by interval. Flag one-sided zeros and differences exceeding both 50 and 1% of the larger total. Separately flag non-opening 15-minute intervals with at least 90% zero volume among at least 20 active securities of the same instrument type and exchange.
- For turnover, use [T29](pitfalls.md). Flag a zero in only one of volume and turnover, deviations above both CNY 100 and 1% of the bar's turnover, or deviations above CNY 10,000. Tag deviations above CNY 1 million separately. Reasons may overlap. Each affected bar contributes one turnover warning. Investigate these warnings without inferring replacement values from other frequencies.
