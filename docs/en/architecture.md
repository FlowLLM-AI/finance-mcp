# Application architecture

[中文](../zh/architecture.md)

Follow the data from an upstream response to a reproducible read. Decide first whether the service or an embedding application owns scheduling and persistence.

[FinanceMcpApp](../../finance_mcp/app.py) assembles the FlowLLM application. After `finance-mcp start`, the remote CLI, HTTP and MCP share the server workspace. The SDK and `start job=…` run in process. All four interfaces use the same jobs and steps for input validation and data access.

## Who stores the data?

![Service and embedded storage](../figure/embedded.svg)

Finance Watch can call `finance_mcp.feeds` in memory for CLS changes and the current Binance daily bar. Watch schedules collection, deduplicates changes and persists them with the cursor through its ReMe backend. No running Finance MCP service or shared filesystem is required.

## Trace a read

Run `finance-mcp news_read source=cls limit=5` in terminal B to trace a [service request](api.md). The following standalone SDK call prints 0 for an empty workspace.

```python
import asyncio

from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        if not result.success:
            raise RuntimeError(result.metadata["error"])
        print(len(result.answer["items"]))


asyncio.run(main())
```

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) maps `news_read` to `NewsRead`. The application loads classes exported by [steps](../../finance_mcp/steps/__init__.py) and [components](../../finance_mcp/components/__init__.py).
2. [NewsRead](../../finance_mcp/steps/news.py) validates `NewsQuery` and checks the caller’s access to `cls`. It reads local JSONL under a directory lock. Only a named consumer updates `cursors.json`.
3. The Step sets `response.answer` to a dictionary with `items`. FlowLLM returns the result with `success` and `metadata`.

## Trace a download

| Job | Step | Storage and merge key |
| --- | --- | --- |
| `news_download`, `news_poll_cron` | [NewsDownload](../../finance_mcp/steps/news.py) | Append versions by Shanghai receipt day |
| `market_download`, `market_minutes_cron` | [MarketDownload](../../finance_mcp/steps/market.py) | Daily Parquet by year, minutes by UTC day, keyed by `open_time` |

Each schedule reuses the download Step at startup and on each tick. The Step’s `download()` fetches data into memory via the [HTTP helper](../../finance_mcp/utils/http.py). Its `execute()` checks the target, selects dates and writes through [directory locks and atomic replacement](../../finance_mcp/utils/files.py).

Use `from finance_mcp import feeds` for in-memory data. Call `await feeds.news_read(source="cls", start=start, end=end, cursor=cursor, limit=20)` with timezone-aware bounds. Start with `cursor=None` and persist the returned `items` and `next_cursor` together.

Python callers can use `await feeds.market_realtime(dataset="binance_daily", symbol="BTCUSDT")` to fetch one live candle for the current UTC+8 day. The dictionary contains an aware midnight `open_time` and decimal `open` and `close` prices. The close is the latest price during the day. This call never writes to the minute archive.

A write replaces one file at a time. A long candle download saves batches of up to seven days. After an interruption, repeat the fixed range and let the writer merge it with saved rows.

## Add a source

Use a Step for a source that writes daily files. When several jobs share a rate limit and storage, follow the [Tushare component](data.md) example. Each Step checks the current caller’s permissions before accessing data.

[Development and tests](../../CONTRIBUTING.md) · [Job reference](tools.md) · [Documentation](index.md)
