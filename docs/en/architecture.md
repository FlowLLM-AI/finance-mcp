# Application architecture

[中文](../zh/architecture.md)

Follow the data from an upstream response to a reproducible read. Decide first whether the service or an embedding application owns scheduling and persistence.

[FinanceMcpApp](../../finance_mcp/app.py) assembles the FlowLLM application. After `finance-mcp start`, the remote CLI, HTTP and MCP share the server workspace. The SDK and `run …` run in process. All four interfaces use the same jobs and steps for input validation and data access.

| If you need to change… | Start with… |
| --- | --- |
| Which jobs are visible or when they run | The [preset](../../finance_mcp/builtin/config/default.yaml) |
| Who can query a source or which dates a caller may request | The [Step](../../finance_mcp/steps/) for that job |
| How a provider response is parsed or a partition is published | The domain [component](../../finance_mcp/components/) |

## Who stores the data?

![Service and embedded storage](../figure/embedded.svg)

Finance Watch calls the [news](../../finance_mcp/components/news/) and [market](../../finance_mcp/components/market/) providers directly for news, release calendars and prices. Watch schedules collection, deduplicates changes and persists them with the cursor through its ReMe backend. No running Finance MCP service or shared filesystem is required.

## How jobs select components

Each domain defines its provider contract in `base.py`. Configuration maps named instances to implementations. The Fed and ECB instances below share [RssNews](../../finance_mcp/components/news/backends/rolling.py) and keep independent collection progress.

```yaml
components:
  news:
    fed: {backend: rss}
    ecb: {backend: rss}
```

For news and markets, a Step authorizes the entire batch, then resolves configured catalog names to [BaseNews](../../finance_mcp/components/news/base.py) or [BaseMarket](../../finance_mcp/components/market/base.py) instances. Callers choose sources or instruments. Deployment configuration selects the backend. Tushare uses a fixed `Ref(BaseTushare)` bound to [TusharePro](../../finance_mcp/components/tushare/pro.py) by default.

| Location | Responsibility |
| --- | --- |
| News and market `providers/` | Fetch and parse upstream data independently of the application |
| News and market `backends/` | Implement the base classes using application configuration and shared resources |
| Each domain’s `store.py` | Publish, read and recover local data |
| Tushare [collection](../../finance_mcp/components/tushare/collection/) and [pagination](../../finance_mcp/components/tushare/pagination/) | Plan partitions, resume downloads, check page boundaries and publish revisions |
| Tushare [query](../../finance_mcp/components/tushare/query/), [quality](../../finance_mcp/components/tushare/quality/) and [audit](../../finance_mcp/components/tushare/audit/) | Read authorized views, share validation rules and generate read-only audit reports |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) maps `news_read` to `NewsRead`. [FinanceMcpApp](../../finance_mcp/app.py) registers the components and the market, news and Tushare step packages. FlowLLM discovers each step through its domain’s `__all__`.
2. [NewsRead](../../finance_mcp/steps/news/query.py) validates `NewsQuery` and checks the caller’s access to `cls`. It reads local JSONL under a directory lock. Only a named consumer updates `cursors.json`.
3. The Step sets `response.answer` to a dictionary with `items`. FlowLLM returns the result with `success` and `metadata`.

## Trace a download

| Job | Step | Storage and merge key |
| --- | --- | --- |
| `news_download`, `news_poll_cron` | [NewsDownload](../../finance_mcp/steps/news/download.py) | Append versions by Shanghai receipt day |
| `market_download`, `market_minutes_cron` | [MarketDownload](../../finance_mcp/steps/market/download.py) | Daily Parquet by year, minutes by UTC day, keyed by `open_time` |

The `schedules` section sets the time, the target `job` and an optional `init_job` for startup. Internal jobs validate fixed batches in `steps[].settings.batch`. Remote jobs validate request arguments. Both use the same collection logic. The Step checks the targets and selects dates. Providers fetch data in memory. The archive writer uses [directory locks and atomic replacement](../../finance_mcp/utils/files.py). An interrupted download waits for any active write before releasing its claim.

A write replaces one file at a time. A long candle download saves batches of up to seven days. After an interruption, repeat the fixed range and let the writer merge it with saved rows.

## Embed providers in another application

```python
from finance_mcp.components.market import binance, commodities
from finance_mcp.components.news import cls, rolling
```

| Call | Result |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | CLS `items` and `next_cursor`. Use timezone-aware bounds. Start with `cursor=None` and commit the cursor with its items. |
| `await rolling.download("fed")` | The current Fed release window. Pass `"fomc_calendar"` for meeting dates. |
| `await binance.current_day("BTCUSDT")` | Today’s UTC+8 candle with `closed=False`. Its `close` is the latest price. For closed bars, call `binance.history("BTCUSDT", start, end, daily=False)` with timezone-aware bounds on whole minutes. Use Shanghai midnights for `daily=True`. The end is exclusive. |
| `await commodities.spot("XAU")` | A gold price snapshot. For daily metal history, pass a quota callback to `commodities.daily` that runs before each attempt. |

## Add a source

Keep requests and parsing in the matching domain under `components/`, and archive access in its `store.py`. Reuse download and query operations in the corresponding package under `steps/`. When several jobs share a rate limit and storage, follow the [Tushare component](data.md) example. Each Step checks the current caller’s permissions before accessing data.

[Development and tests](../../CONTRIBUTING.md) · [Job reference](tools.md) · [Documentation](index.md)
