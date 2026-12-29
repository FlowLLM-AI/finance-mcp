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

[Check all 19 default schedules](configuration.md). Starting the service can consume provider quotas. Two dedicated Tushare APIs, `rt_k` and `rt_etf_k`, run only on demand. Another 231 general APIs accept provider parameters.

## Walk through a BTC gap

Check one UTC day through the running service. Include the start and exclude the end. `days=1` selects a [rolling window](klines.md) that may cross midnight.

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

Inspect `days` and `complete`. A full day has 1,440 unique closed minutes. For gaps, save [operations.yaml](../examples/operations.yaml) with just `market_download` enabled. The following local command contacts Binance. Run it in the service launch directory to use the same workspace.

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

Repeat the coverage check. `rows` includes overlapping records and `inserted` counts newly inserted ones. The 08:10 Shanghai check also compares the previous Shanghai day with its official daily bar.

![Check the missing 12:03 minute, retry the UTC day and verify 1,440 distinct timestamps](../figure/readme-repair.svg)

If the second check still reports a gap, compare the request dates, symbol and [workspace](workspace.md) before retrying. A local `run` command writes to the machine where you execute it. A remote read checks the server’s files.

## Read the evidence for a gap

For the example above, the [coverage check](../../finance_mcp/plugins/finance/data/market/coverage.py) reports the missing minute as a half-open interval. Here is an example excerpt from one element of `days`.

```json
{
  "day": "2026-12-15",
  "status": "missing",
  "expected": 1440,
  "rows": 1439,
  "duplicates": 0,
  "missing": [["2026-12-15T12:03:00+00:00", "2026-12-15T12:04:00+00:00"]]
}
```

This interval contains exactly one missing open time. After repair, check `status=complete`, `duplicates=0` and `missing=[]` on the same day. For `status=damaged`, inspect the file and metadata first. A row count alone cannot validate integrity.

## Diagnose a failed batch

1. Add `--json` to download commands when you need the full result. Inspect `metadata.failures` and `metadata.completed` before repeating any requests. Check [market hours](tushare/schedule.md) and [rate limits](tushare/limits.md) before retrying an unchanged request.
2. Check the [workspace](workspace.md). Tushare minute retries can reuse completed batches. A partial real-time window may still need individual symbols repaired.
3. Keep the request and `revision`. [Tushare coverage](tushare/storage.md) checks the file against its digest. Check the expected instruments and timestamps separately.

[Data pitfalls](field-notes.md)
