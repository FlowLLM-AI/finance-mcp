# Manage downloads

[中文](../zh/downloads.md)

A catalog entry tells you an API exists. Check the local workspace and the account’s access separately before requesting more data.

## Find the right job

| Data | Scheduled work | Recover from a gap |
| --- | --- | --- |
| [News and calendars](news.md) | Poll seven feeds and refresh two calendars | CLS accepts dates. Other feeds keep what the collector actually received |
| [BTC](klines.md) | Download minutes and official daily bars independently | Inspect missing minutes, retry a range and verify again |
| [Commodities](commodities.md) | Save observations and five-minute snapshots | Respect the quote date. Missed spot samples cannot be reconstructed |
| [Tushare](tushare/overview.md) | 53 scheduled datasets across 13 jobs | Check trading dates, prerequisite tables, account limits and failed batches |

[Check all 19 default jobs](configuration.md). Starting the service can consume provider quotas. Tushare’s other 232 API names take parameters on demand.

## Walk through a BTC gap

Check one UTC day through the running service. The end date is exclusive.

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

Inspect `answer.days` and `answer.complete`. A full day has 1,440 unique closed minutes. If there are gaps, run the following command from the service launch directory using the same workspace. It requests data from Binance.

```sh
finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

Repeat the coverage check. `rows` includes overlapping records and `inserted` counts newly inserted ones. The 08:10 Shanghai check also compares the previous Shanghai day with its official daily bar.

## Diagnose a failed batch

1. Read `metadata.failures`. Check [market hours](tushare/schedule.md) and [rate limits](tushare/limits.md) before retrying an unchanged request.
2. Check the [workspace](workspace.md). Tushare minute retries can reuse completed batches. A partial real-time window may still need individual symbols repaired.
3. Keep the request and `revision`. [Tushare coverage](tushare/storage.md) checks the file against its digest. Check the expected instruments and timestamps separately.

[Role permissions](configuration.md) · [Data pitfalls](field-notes.md)
