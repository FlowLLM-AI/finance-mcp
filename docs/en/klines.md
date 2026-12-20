# BTC prices and coverage

[中文](../zh/klines.md)

Use `binance_daily` for yesterday’s close, `market_realtime` for today’s open bar and `binance_1min` to investigate missing minutes. See [oil and metals](commodities.md) for commodity quotes.

Run local downloads in the server launch directory. Remote downloads and live prices need authentication. `market_catalog` lists default symbols, units, keys, time zones and availability. Select one dataset when passing `symbols`.

```sh
finance-mcp market_catalog
finance-mcp start job=market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
finance-mcp start job=market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

A full UTC day has 1,440 distinct minutes. Comparing two closing prices exactly 24 hours apart takes 1,441 consecutive bars. See [commodities](commodities.md) for other units.

## Three BTC time windows

- `binance_daily` fetches official closed Shanghai days independently. Start with seven days. Update at 00:05 and retry gaps at 08:05 and 20:05 Shanghai time. Compare the last two closes for yesterday’s change.
- `market_realtime` returns today’s Shanghai candle with `closed=false`. Compare its live close to today’s open. It stays out of historical files.
- `binance_1min` starts with 24 hours and revisits five minutes each minute. A 24-hour change needs 1,441 consecutive closes. At 08:10 verify yesterday’s UTC minutes, repair gaps and compare a full Shanghai day against the daily bar.

![A Shanghai day spans two UTC files](../figure/utc-day.svg)

## Why does the latest minute look old?

[Binance bars](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) use `open_time` to label the start of the interval. At 15:57:30 Shanghai time, the 15:57 bar is still open. The last closed bar is labeled 15:56. Measure the write delay from `open_time + 1 minute` to the first local write.

These two local BTCUSDT observations use Shanghai time. Network and disk latency vary, so neither sample sets an upper bound.

| Open | Close | First write | Delay after close |
| --- | --- | --- | ---: |
| 15:55:00 | 15:56:00 | 15:56:05.23 | 5.23 s |
| 15:56:00 | 15:57:00 | 15:57:00.62 | 0.62 s |

Repeated writes to the daily file make its modification time unsuitable for measuring individual bars. A six-row response can add just one new bar when five overlap. Compare `rows` with `inserted`. UTC files roll over at 08:00 Shanghai time.

## Oil and metals

At 08:05 and 20:05 update `wti_daily` in USD per barrel. Use actual EIA Cushing spot observation dates from DataHub. A day with no quote yields `no_observation`, never a zero price.

Metal snapshots are enabled by default. Set `FINANCE_METALS_ENABLED=0` to disable both snapshots and daily bars. `metals_spot` stores XAU and XAG snapshots by quote time. `metals_daily` also requires `GOLD_API_KEY` for UTC daily OHLC. The workspace allows ten history requests per hour including retries.

[Create a free Gold API account](https://gold-api.com/signup), generate a key under Dashboard → API Keys, set `GOLD_API_KEY` in the service environment and restart. FlowLLM 0.4.5+ supports [automatic `.env` loading](configuration.md). Check `metals_daily.enabled` with `finance-mcp market_catalog`. It indicates configuration only. Verify the actual download separately. [Free history and OHLC share ten requests per hour](https://gold-api.com/faqs).

Gold and silver share one rolling 60-minute budget per workspace. Each history attempt reserves a slot before network access, including failed requests and retries. Startup requests up to five days per symbol. Attempt eleven stops locally with `gold_hourly_limit` and leaves missing days pending. Spot quotes use a separate quota. Account for other workspaces or apps sharing the key separately. The local counter lives in `resource/market/.state/metals_daily/requests.json`.

## Storage and queries

Under `resource/market/<dataset>/<symbol>/` daily bars use `YYYY.parquet` and intraday data uses `YYYY/YYYYMMDD.parquet`. The market root contains checksums and revisions in `.state/`, merged retry intervals in `.pending/` and logs in `.observations/`. Up to six previous annual files survive edits. `rows` includes overlap while `inserted` counts additions.

Reads and checks default to the latest stored day. Include `start` and exclude `end`. Reads return ascending timestamps and decimal strings. `offset` starts at zero, `limit` defaults to 2,000 with a maximum of 10,000. Coverage reports counts, gaps and checksum status by day. Irregular observations return `null` for completeness.

[Job reference](tools.md) · [Schedules](configuration.md)
