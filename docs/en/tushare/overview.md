# Tushare guide

[中文](../../zh/tushare/overview.md)

For one session of A-share prices, choose `daily` and a trading date. For another market, use its own calendar and universe before requesting a partition.

Start with the exchange calendar and security list, then fetch one session. Downloads need provider access. Reading local files needs no provider token. These examples target the source checkout. All 13 Tushare schedules are enabled by default and skip when `TUSHARE_TOKEN` is missing.

[Browse 287 APIs](catalog.md) · [Explore the schedule](schedule.md) · [Workspace layout](workspace.md) · [Retention](storage.md)

**Upgrading to 0.2.2**　The old Connector modules have been removed. If you used Tushare from a development checkout, switch to `from finance_mcp import Market, Snapshot` and download into a fresh resource directory. Existing files are not migrated automatically. See [storage and versions](storage.md).

![55 dedicated rules and 232 on-demand APIs](../../figure/tushare-map.svg)

## Download and verify one session

Follow the [quickstart](../quickstart.md) to install from source. Set `TUSHARE_TOKEN` in the service environment. Optionally set `TUSHARE_BASE_URL` to an independent [proxy](../../../scripts/tushare_proxy.py). Remote calls also need [service authorization](../configuration.md). Replace the date with a closed session.

```bash
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

A true `complete` means the file passes checksum verification. Check session dates, row counts and symbols separately. Distinguish a holiday from an empty response, a denied request or a failed download.

## Choose a market

[Stocks](stocks.md) · [ETFs](etf.md) · [Domestic indices](indices.md) · [Hong Kong](hk.md) · [US and global indices](us-global.md)

For intraday data see [live minutes](realtime.md). Review [quota and protected hours](limits.md) before bulk collection. The [component guide](../data.md) covers index lists and custom rules.
