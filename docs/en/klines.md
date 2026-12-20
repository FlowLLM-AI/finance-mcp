# Market data and coverage

[中文](../zh/klines.md)

Run local downloads in the server launch directory. Remote downloads and live prices need authentication. `market_catalog` lists default symbols, units, keys, time zones and availability. Select one dataset when passing `symbols`.

```sh
finance-mcp market_catalog
finance-mcp start job=market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
finance-mcp start job=market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

## Three BTC time windows

- `binance_daily` fetches official closed Shanghai days independently. Start with seven days. Update at 00:05 and retry gaps at 08:05 and 20:05 Shanghai time. Compare the last two closes for yesterday’s change.
- `market_realtime` returns today’s Shanghai candle with `closed=false`. Compare its live close to today’s open. It stays out of historical files.
- `binance_1min` starts with 24 hours and revisits five minutes each minute. A 24-hour change needs 1,441 consecutive closes. At 08:10 verify yesterday’s UTC minutes, repair gaps and compare a full Shanghai day against the daily bar.

![A Shanghai day spans two UTC files](../figure/utc-day.svg)

## Oil and metals

At 08:05 and 20:05 update `wti_daily` in USD per barrel. Use actual EIA Cushing spot observation dates from DataHub. A day with no quote yields `no_observation`, never a zero price.

Metals are off by default. Verify access and units before setting `FINANCE_METALS_ENABLED=1`. `metals_spot` stores XAU and XAG snapshots by quote time. `metals_daily` also requires `GOLD_API_KEY` for UTC daily OHLC. The workspace allows ten history requests per hour including retries.

## Storage and queries

Under `resource/market/<dataset>/<symbol>/` daily bars use `YYYY.parquet` and intraday data uses `YYYY/YYYYMMDD.parquet`. The market root contains checksums and revisions in `.state/`, merged retry intervals in `.pending/` and logs in `.observations/`. Up to six previous annual files survive edits. `rows` includes overlap while `inserted` counts additions.

Reads and checks default to the latest stored day. Include `start` and exclude `end`. Reads return ascending timestamps and decimal strings. `offset` starts at zero, `limit` defaults to 2,000 with a maximum of 10,000. Coverage reports counts, gaps and checksum status by day. Irregular observations return `null` for completeness.

[Job reference](tools.md) · [Schedules](configuration.md)
