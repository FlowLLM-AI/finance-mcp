# Application architecture

[中文](../zh/architecture.md)

[FinanceMcpApp](../../finance_mcp/app.py) assembles the FlowLLM application. After `finance-mcp start`, the remote CLI, HTTP and MCP share the server workspace. The SDK and `start job=…` run in process. All four interfaces use the same jobs and steps for input validation and data access.

## Trace a read

Run `finance-mcp cls_news_read limit=5` in terminal B to trace a [service request](api.md). The following standalone SDK call prints 0 for an empty workspace.

```python
import asyncio

from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("cls_news_read", limit=5)
        if not result.success:
            raise RuntimeError(result.metadata["error"])
        print(len(result.answer["items"]))


asyncio.run(main())
```

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) maps `cls_news_read` to `cls_news_read_step`. The application loads classes exported by [steps](../../finance_mcp/steps/__init__.py) and [connector](../../finance_mcp/components/connector/__init__.py).
2. [ClsNewsReadStep](../../finance_mcp/steps/connector/news/cls.py) validates `NewsRead` and checks the caller’s access to `cls_news`. It reads local JSONL under a directory lock. Only a named consumer updates `cursors.json`.
3. The Step sets `response.answer` to a dictionary with `items`. FlowLLM returns the result with `success` and `metadata`.

## Trace a download

| Job | Step | Storage and merge key |
| --- | --- | --- |
| `cls_news_download`, `cls_news_cron` | [ClsNewsDownloadStep](../../finance_mcp/steps/connector/news/cls.py) | One JSONL file per Shanghai day, keyed by `news_id` |
| `binance_klines_download`, `binance_klines_cron` | [BinanceKlinesDownloadStep](../../finance_mcp/steps/connector/binance/klines.py) | One Parquet file per symbol and UTC day, keyed by `open_time` |

Each schedule reuses the download Step at startup and on each tick. The Step’s `download()` fetches data into memory via the [HTTP helper](../../finance_mcp/utils/http.py). Its `execute()` checks the target, selects dates and writes through [directory locks and atomic replacement](../../finance_mcp/utils/files.py).

Python callers can use `await BinanceKlinesDownloadStep.download_daily("BTCUSDT")` to fetch one live candle for the current UTC+8 day. The dictionary contains an aware midnight `open_time` and decimal `open` and `close` prices. The close is the latest price during the day. This call never writes to the minute archive.

A write replaces one file at a time. A long candle download saves batches of up to seven days. After an interruption, repeat the fixed range and let the writer merge it with saved rows.

## Add a source

Use a plain Step for a source that fits the daily file pattern. Choose a [custom connector](data.md) when you need per-page checkpoints, independent revisions or completion events. The built-in jobs write the files above directly.

[Development and tests](../../CONTRIBUTING.md) · [Job reference](tools.md) · [Documentation](index.md)
