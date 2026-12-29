# BTC prices and coverage

[中文](../zh/klines.md)

Use `binance_daily` for yesterday’s close, `market_realtime` for today’s open bar and `binance_1min` to investigate missing minutes. See [oil and metals](commodities.md) for commodity quotes.

Read the archive on a running service first. `market_catalog` lists symbols, units, keys, time zones and collection status.

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
```

For minute bars, `days=1` counts back 24 hours from the end of the latest closed minute. It can span two UTC dates. For a full UTC day, use [an inclusive start and exclusive end](downloads.md). An explicit date range entirely beyond the closed interval returns `status: "not_closed"`.

![A UTC calendar day and a rolling 24-hour window start at different times](../figure/minute-window.svg)

To fetch data, save the [operator example](../examples/operations.yaml) as `operations.yaml`. Keep only `market_download` and `market_realtime`. Work in the service launch directory with the same workspace. Select a single dataset when specifying `symbols`.

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min","binance_daily"]'
finance-mcp run config=operations.yaml market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

## Three BTC time windows

- `binance_daily` fetches official closed Shanghai days independently. Start with seven days. Update at 00:05 and retry gaps at 08:05 and 20:05 Shanghai time. Compare the last two closes for yesterday’s change.
- `market_realtime` returns today’s Shanghai candle with `closed=false`. Compare its live close to today’s open. It stays out of historical files.
- `binance_1min` starts with 24 hours and revisits five minutes each minute. At 08:10 verify yesterday’s UTC minutes, repair gaps and compare a full Shanghai day against the daily bar.

![A Shanghai day spans two UTC files](../figure/utc-day.svg)

For December 19 in Shanghai, take the December 18 UTC file from 16:00 onward and the December 19 file before 16:00. Check for 480 and 960 distinct open times respectively. [Repair each affected UTC day](downloads.md) if either part has gaps.

## Why does the latest minute look old?

[Binance bars](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) use `open_time` to label the start of the interval. At 15:57:30 Shanghai time, the 15:57 bar is still open. The last closed bar is labeled 15:56. Measure the write delay from `open_time + 1 minute` to the first local write.

These two local BTCUSDT observations use Shanghai time. Network and disk latency vary, so neither sample sets an upper bound.

| Open | Close | First write | Delay after close |
| --- | --- | --- | ---: |
| 15:55:00 | 15:56:00 | 15:56:05.23 | 5.23 s |
| 15:56:00 | 15:57:00 | 15:57:00.62 | 0.62 s |

Repeated writes to the daily file make its modification time unsuitable for measuring individual bars. A six-row response can add just one new bar when five overlap. Compare `rows` with `inserted`. UTC files roll over at 08:00 Shanghai time.

To compare two closes exactly 24 hours apart, include both endpoints for 1,441 consecutive closing prices. Save `versions` on each page.

## Storage and queries

Under `resource/market/<dataset>/<symbol>/` daily bars use `YYYY.parquet` and intraday data uses `YYYY/YYYYMMDD.parquet`. The market root contains checksums and revisions in `.state/`, merged retry intervals in `.pending/` and logs in `.observations/`. After a daily correction, the archive retains up to six previous versions of that year’s file. Use the revisions in `versions` to identify the files used in your calculation.

Reads and checks default to the latest stored day. Include `start` and exclude `end`. Reads return ascending timestamps and decimal strings. `offset` starts at zero, `limit` defaults to 2,000 with a maximum of 10,000. Coverage reports counts, gaps and checksum status by day. Irregular observations return `null` for completeness.

[Job reference](tools.md) · [Schedules](configuration.md)
