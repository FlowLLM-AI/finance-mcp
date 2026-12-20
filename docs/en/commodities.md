# Oil, gold and silver

[中文](../zh/commodities.md)

If a live gold price is visible but yesterday’s bar is missing, check `metals_daily.enabled` in `market_catalog`. For oil, verify the observation date first.

Start by checking the units and the observation time. The commands read saved partitions in the service workspace.

```sh
finance-mcp market_read dataset=wti_daily symbol=WTI limit=5
finance-mcp market_read dataset=metals_daily symbol=XAU limit=5
finance-mcp market_read dataset=metals_spot symbol=XAG limit=5
```

## WTI spot prices

DataHub publishes the EIA Cushing spot series in USD per barrel. Updates run at 08:05 and 20:05 Shanghai time. Use the observation date in `rows`. `no_observation` records a missing quote. Leave the value missing and preserve any genuine negative price. `complete=null` means there is no continuous minute grid to check.

## Snapshots and daily bars

XAU and XAG use USD per troy ounce. Snapshots run every five minutes without a provider key. The quote time identifies a sample. You cannot recover a missed intraday quote from a daily bar.

For UTC daily OHLC, [register for Gold API](https://gold-api.com/signup) and create a key in Dashboard → API Keys. Set `GOLD_API_KEY` in the service environment and restart. The workspace counts both metals and retries against a shared ten historical requests per hour. Other workspaces using the same key have separate counters. To stop both collectors set `FINANCE_METALS_ENABLED=0`. Check `answer.metals_daily.enabled` in `market_catalog` before retrying.

[Coverage and dates](klines.md) · [Credentials](configuration.md)
