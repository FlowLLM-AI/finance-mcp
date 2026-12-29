# Application architecture

[中文](../zh/architecture.md)

Follow the data from an upstream response to a reproducible read. Decide first whether the service or an embedding application owns scheduling and persistence.

[FinanceMcpApp](../../finance_mcp/core/application.py) inherits directly from `reme_app.Application` and declares the application name, version and [default configuration](../../finance_mcp/builtin/config/default.yaml). The `finance` entry in `finance_mcp.plugins` points to [one manifest](../../finance_mcp/plugins/finance/plugin.yaml). News, market and Tushare jobs share this manifest and define their own components, inputs and steps.

After `finance-mcp start`, the remote CLI, HTTP and MCP share the server workspace. The SDK and `run …` run in process. All four interfaces use the same jobs and steps for input validation and data access.

| If you need to change… | Start with… |
| --- | --- |
| Which jobs are visible or when they run | [Plugin manifest](../../finance_mcp/plugins/finance/plugin.yaml) |
| Accepted parameters and dates | [News](../../finance_mcp/plugins/finance/schema/news.py), [market](../../finance_mcp/plugins/finance/schema/market.py) and [Tushare](../../finance_mcp/plugins/finance/schema/tushare.py) models |
| Which configured sources a request uses | The job’s [Step](../../finance_mcp/plugins/finance/steps/news/) |
| How a provider response is parsed or a partition is published | The domain [providers](../../finance_mcp/plugins/finance/providers/news/) and [data stores](../../finance_mcp/plugins/finance/data/news/) |

## How the plugin loads

1. The [entry point](../../pyproject.toml) maps `finance` to [`plugins/finance/`](../../finance_mcp/plugins/finance/). With `plugins=[]` the application loads only system jobs.
2. The [manifest](../../finance_mcp/plugins/finance/plugin.yaml) lists implementation modules under `backends`. For example, `steps.news.query` registers `news_read_step`. Clients invoke the job named `news_read`.
3. Component packages export the contract from `base.py` and concrete classes from their defining modules. Initializers contain only imports and `__all__`. Provider and archive imports work independently of application startup.

## Who stores the data?

![Service and embedded storage](../figure/embedded.svg)

Applications can call the [news](../../finance_mcp/plugins/finance/providers/news/) and [market](../../finance_mcp/plugins/finance/providers/market/) providers directly. The caller owns scheduling, deduplication and storage.

## How jobs select components

Each domain defines its provider contract in `components/<domain>/base.py`. Configuration maps named instances to implementations. The Fed and ECB instances below share [RssNews](../../finance_mcp/plugins/finance/components/news/rolling.py) and keep independent collection progress. The instance name `fed` is also the catalog and archive key. Within one component type, two plugins cannot declare the same instance name. Bind each source only once per Step.

```yaml
components:
  news:
    fed:
      backend: rss
    ecb:
      backend: rss
```

A news provider subclasses `BaseNews`. Its `fetch` method receives a `NewsWindow` with time bounds and recent polling state.

```python
from finance_mcp.plugins.finance.components.news import BaseNews
from finance_mcp.plugins.finance.schema import NewsWindow
```

A Step declares `Ref(BaseNews, many=True)` or `Ref(BaseMarket, many=True)`. Its manifest lists the bound providers. Before starting I/O, the Step checks the whole request against those providers and validates ranges and symbols. Tushare collection uses `Ref(BaseTushare)` with the default [TusharePro](../../finance_mcp/plugins/finance/components/tushare/pro.py) instance.

The managed Tushare component keeps its quota and request logs under `<workspace>/<resource_dir>/tushare`. Processes that need separate storage can [create their own Tushare component](data.md).

| Location | Responsibility |
| --- | --- |
| [Common models](../../finance_mcp/plugins/finance/schema/common.py) and [Step base](../../finance_mcp/plugins/finance/steps/base.py) | Validate date ranges and fixed batches, and translate storage errors at the job boundary |
| News and market `providers/` | Fetch and parse upstream data independently of the application |
| News and market `components/` | Implement the base classes using application configuration and shared resources |
| Each domain’s `data/<domain>/store.py` | Publish, read and recover local data |
| Tushare [collection](../../finance_mcp/plugins/finance/data/tushare/collection/) and [page reader](../../finance_mcp/plugins/finance/providers/tushare/response.py) | Plan partitions, resume downloads, check page boundaries and publish revisions |
| Tushare [query](../../finance_mcp/plugins/finance/data/tushare/query/), [quality](../../finance_mcp/plugins/finance/data/tushare/quality/) and [audit](../../finance_mcp/plugins/finance/data/tushare/audit/) | Read published views, share validation rules and generate read-only audit reports |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) selects `finance`. The [manifest](../../finance_mcp/plugins/finance/plugin.yaml) lists the modules containing `@register` classes and binds `news_read` to `NewsReadStep`.
2. [NewsReadStep](../../finance_mcp/plugins/finance/steps/news/query.py) reads a validated `NewsReadRequest` from `ctx.request`. The archive selects one visible version per article. Only `news_read_changes` with a named consumer updates `cursors.json`.
3. The Step returns a dictionary containing `items`. The framework wraps this answer with `success` and `metadata`.

## Trace a download

| Job | Step | Storage and merge key |
| --- | --- | --- |
| `news_download`, `news_poll_cron` | [NewsDownloadStep / ScheduledNewsDownloadStep](../../finance_mcp/plugins/finance/steps/news/download.py) | Append versions by Shanghai receipt day |
| `market_download`, `market_minutes_cron` | [MarketDownloadStep / ScheduledMarketDownloadStep](../../finance_mcp/plugins/finance/steps/market/download.py) | Daily Parquet by year, minutes by UTC day, keyed by `open_time` |

The `schedules` section sets the time, the target `job` and an optional `on_start` for startup. Internal jobs validate fixed batches in `steps[].settings.batch`. Remote jobs validate request arguments. Both use the same collection logic. The Step checks the targets and selects dates. Providers fetch data in memory. The archive writer uses [directory locks and atomic replacement](../../finance_mcp/core/files.py). An interrupted download waits for any active write before releasing its claim.

A failed startup collection records the error and waits for the next scheduled run. For a partial failure, inspect `metadata.completed` and `metadata.failures`. Successfully published data remains available.

Each atomic replacement covers one file. Long BTC minute requests are split into [history windows](../../finance_mcp/plugins/finance/data/market/history.py). Retrying the same fixed range after interruption merges rows by `open_time`.

## Embed providers in another application

```python
from finance_mcp.plugins.finance.providers.market import binance, commodities
from finance_mcp.plugins.finance.providers.news import cls, rolling
```

| Call | Result |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | CLS `items` and `next_cursor`. Use timezone-aware bounds. Start with `cursor=None` and commit the cursor with its items. |
| `await rolling.download("fed")` | The current Fed release window. Pass `"fomc_calendar"` for meeting dates. |
| `await binance.current_day("BTCUSDT")` | Today’s UTC+8 candle with `closed=False`. Its `close` is the latest price. For closed bars, call `binance.history("BTCUSDT", start, end, daily=False)` with timezone-aware bounds on whole minutes. Use Shanghai midnights for `daily=True`. The end is exclusive. |
| `await commodities.spot("XAU")` | A gold price snapshot. For daily metal history, pass a quota callback to `commodities.daily` that runs before each attempt. |

## Add a source

Keep upstream requests and parsing in `providers/<domain>/` and archive access in `data/<domain>/store.py`. Reuse the operations in `steps/`. List modules defining new backends in the owning plugin manifest and add provider references to the relevant steps.

Use one feed as a small review unit. Compare the [catalog](../../finance_mcp/plugins/finance/resources/news/catalog.json), [provider](../../finance_mcp/plugins/finance/providers/news/cls.py), [registered adapter](../../finance_mcp/plugins/finance/components/news/cls.py) and [manifest](../../finance_mcp/plugins/finance/plugin.yaml). Verify a duplicate poll, a correction and an upstream failure using mocked responses. Check the [replay result](replay.md) before changing receipt or cursor semantics.

```sh
python -m pytest tests/test_providers.py tests/test_news.py tests/test_plugins.py -q
```

[Development and tests](../../CONTRIBUTING.md) · [Job reference](tools.md)
