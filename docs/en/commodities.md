# Oil, gold and silver

[中文](../zh/commodities.md)

If a live gold price is visible but yesterday’s bar is missing, check `metals_daily.enabled` in `market_catalog`. For oil, verify the observation date first.

These calls read the archive. Without a date range, each query covers only the latest stored day. `limit=5` caps the number of rows. To compare observation dates, pass a range as in the first command. `enabled=false` prevents new downloads and leaves existing files readable.

```sh
finance-mcp market_read dataset=wti_daily symbol=WTI start=2026-12-04 end=2026-12-09 limit=5
finance-mcp market_read dataset=metals_daily symbol=XAU limit=5
finance-mcp market_read dataset=metals_spot symbol=XAG limit=5
```

## WTI spot prices

DataHub publishes the EIA Cushing spot series in USD per barrel. Updates run at 08:05 and 20:05 Shanghai time. Use the observation date in `rows`. `no_observation` records a missing quote. Leave the value missing and preserve any genuine negative price. `complete=null` means there is no continuous minute grid to check.

**Checking for a missed observation** Compare the latest quoted date and price in [EIA Cushing spot prices](https://www.eia.gov/dnav/pet/hist/RWTCD.htm), the [DataHub daily file](https://datahub.io/core/oil-prices/_r/-/data/wti-daily.csv) and the local archive. The [same series on FRED](https://fred.stlouisfed.org/series/DCOILWTICO) offers a cross-check. Record the observation date, release date and local fetch time separately.

- When all three agree, display the observation date and wait for the next release. Leave later dates unfilled.
- When EIA has updated but DataHub still lags, flag the distribution delay. Keep futures settlements out of the series.
- If the archive still trails DataHub after the next successful run, check the request, date parsing and publication before fetching the affected dates again. Preserve versions and review price revisions for the same date separately.

## Snapshots and daily bars

XAU and XAG use USD per troy ounce. Snapshots run every five minutes without a provider key. The quote time identifies a sample. You cannot recover a missed intraday quote from a daily bar.

For UTC daily OHLC, [register for Gold API](https://gold-api.com/signup) and create a key in Dashboard → API Keys. Set `GOLD_API_KEY` in the service environment, then stop and start the service to pick up the new value. Check `metals_daily.enabled` in `market_catalog`, then confirm the download succeeded. Set `FINANCE_METALS_ENABLED=0` to stop both collectors.

## When a history request hits the limit

Gold and silver share one rolling 60-minute budget per workspace. Each history attempt reserves a slot before network access, including failed requests and retries. Startup requests up to five days per symbol. Attempt eleven stops locally with `gold_hourly_limit` and leaves missing days pending. Spot quotes use a separate quota. Account for other workspaces or apps sharing the key separately. The local counter lives in `resource/market/.state/metals_daily/requests.json`.

[Credentials](configuration.md)
