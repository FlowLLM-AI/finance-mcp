# Binance minute candles

[中文](../zh/klines.md)

Run `finance-mcp start` in terminal A as shown in the [quickstart](quickstart.md). Run the commands below in terminal B. Files live in the **server’s workspace**. Local access needs no token by default. For a custom address or authentication, [configure the client](configuration.md) first.

`binance_klines_download` saves closed one-minute spot candles and reports changed files. Run the pandas example in the server’s launch directory to read prices.

## Update a symbol

```sh
finance-mcp binance_klines_download
finance-mcp binance_klines_download symbol=ETHUSDT days=7
```

- The default symbol is `BTCUSDT`. With no date options, a new symbol starts with the last 24 hours. Subsequent calls overlap the last five saved minutes to catch corrections.
- `days=7` refreshes the last 7 × 24 hours up to the current minute. The open candle is excluded.
- `answer.rows` counts fetched rows, including overlaps. Fetching six rows may add just one. `answer.files` contains only rewritten files, relative to `.finance-mcp/resource/binance_klines/{symbol}/`.

## Read a full Shanghai day

Files roll over at midnight UTC, which is 08:00 in Shanghai. For December 15 in Shanghai, combine eight hours from the December 14 file and sixteen from December 15.

![The Shanghai day runs from December 14 at 16:00 UTC to December 15 at 16:00 UTC, split at midnight UTC.](../figure/utc-day.svg)

Download both UTC dates. The end date is exclusive.

```sh
finance-mcp binance_klines_download symbol=BTCUSDT start=2026-12-14 end=2026-12-16
```

Convert to Shanghai time before selecting the date.

```python
from pathlib import Path

import pandas as pd

root = Path(".finance-mcp/resource/binance_klines/BTCUSDT/2026/12")
bars = pd.concat([pd.read_parquet(root / name) for name in ("14.parquet", "15.parquet")])
local = bars.set_index("open_time").sort_index().tz_convert("Asia/Shanghai")
day = local.loc["2026-12-15"]
print(len(day), day.index.min(), day.index.max())
```

For this complete day, expect 1,440 rows from 00:00 through 23:59. A repeat download can leave `files` empty while both files remain readable.

## Interpret the columns

| Column | Meaning |
| --- | --- |
| `open_time` | UTC minute start. At 15:57:30 the latest closed candle can be labeled 15:56 |
| `open`, `high`, `low`, `close` | Prices in the quote asset per unit of the base asset |
| `volume`, `quote_volume` | Traded amounts in base and quote units, respectively |
| `trade_count` | Number of trades in the minute |
| `taker_buy_volume`, `taker_buy_quote_volume` | Taker buy amounts in base and quote units |

The writer merges by `open_time` within each UTC day. A timestamp marks the start of the minute. To measure arrival delay, compare first observation with the end of that minute. A daily file’s modification time changes on later writes.

[Field notes](../../finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) · [Job reference](tools.md) · [Documentation](index.md)
