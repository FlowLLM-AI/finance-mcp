# Application architecture

[中文](../zh/architecture.md)

Follow the data from an upstream response to a reproducible read. Decide first whether the service or an embedding application owns scheduling and persistence.

[FinanceMcpApp](../../finance_mcp/core/application.py) inherits from `reme.app.Application`. The name `finance-mcp` selects the `finance_mcp.plugins` entry point group. The [default configuration](../../finance_mcp/builtin/config/default.yaml) enables all three financial plugins. To check just the news plugin without starting collection, run `finance-mcp config check 'plugins=["finance-news"]'`.

After `finance-mcp start`, the remote CLI, HTTP and MCP share the server workspace. The SDK and `run …` run in process. All four interfaces use the same jobs and steps for input validation and data access.

| If you need to change… | Start with… |
| --- | --- |
| Which jobs are visible or when they run | [Plugin manifests](../../finance_mcp/plugins/) |
| Which sources and dates are valid | The [Step](../../finance_mcp/plugins/news/steps/) for that job |
| How a provider response is parsed or a partition is published | The domain [providers](../../finance_mcp/plugins/news/providers/) and [data stores](../../finance_mcp/plugins/news/data/) |

## Who stores the data?

![Service and embedded storage](../figure/embedded.svg)

Applications can call the [news](../../finance_mcp/plugins/news/providers/) and [market](../../finance_mcp/plugins/market/providers/) providers directly. The caller owns scheduling, deduplication and storage. ReMe’s optional Auto Finance plugin ships its own collectors and keeps its cursors in ReMe. It requires no Finance MCP installation or shared workspace.

## How jobs select components

Each domain defines its provider contract in `components/base.py`. Configuration maps named instances to implementations. The Fed and ECB instances below share [RssNews](../../finance_mcp/plugins/news/components/rolling.py) and keep independent collection progress. If two plugins define a component named `fed`, the component reference becomes `finance-news.fed`. The data source and its archive still use `fed`. Bind each source only once per Step.

```yaml
components:
  news:
    fed:
      backend: rss
    ecb:
      backend: rss
```

A Step declares `Ref(BaseNews, many=True)` or `Ref(BaseMarket, many=True)`. Its manifest lists the bound providers. Before starting I/O, the Step checks the whole request against those providers and validates ranges and symbols. Tushare uses `Ref(BaseTushare)` with the default [TusharePro](../../finance_mcp/plugins/tushare/components/pro.py) instance.

A managed Tushare account keeps its quota and request logs in `<workspace>/<resource_dir>/tushare`. For a standalone account, choose a directory explicitly with `TusharePro(store=Market(account_dir))`. Start the provider before passing it to `FinanceMcpApp(borrowed={"tushare": {"default": provider}})`. Applications sharing the provider share its quota. Each application reads and writes partitions in its own workspace. The host closes the provider.

| Location | Responsibility |
| --- | --- |
| News and market `providers/` | Fetch and parse upstream data independently of the application |
| News and market `components/` | Implement the base classes using application configuration and shared resources |
| Each domain’s `data/store.py` | Publish, read and recover local data |
| Tushare [collection](../../finance_mcp/plugins/tushare/collection/) and [pagination](../../finance_mcp/plugins/tushare/pagination/) | Plan partitions, resume downloads, check page boundaries and publish revisions |
| Tushare [query](../../finance_mcp/plugins/tushare/query/), [quality](../../finance_mcp/plugins/tushare/quality/) and [audit](../../finance_mcp/plugins/tushare/audit/) | Read published views, share validation rules and generate read-only audit reports |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) selects the plugins. The [news manifest](../../finance_mcp/plugins/news/plugin.yaml) lists the modules containing `@register` classes and binds `news_read` to `NewsRead`.
2. [NewsRead](../../finance_mcp/plugins/news/steps/query.py) reads a validated `NewsQuery` from `ctx.request`. The archive selects one visible version per article. Only `news_read_changes` with a named consumer updates `cursors.json`.
3. The Step returns a dictionary containing `items`. The framework wraps this answer with `success` and `metadata`.

## Trace a download

| Job | Step | Storage and merge key |
| --- | --- | --- |
| `news_download`, `news_poll_cron` | [NewsDownload](../../finance_mcp/plugins/news/steps/download.py) | Append versions by Shanghai receipt day |
| `market_download`, `market_minutes_cron` | [MarketDownload](../../finance_mcp/plugins/market/steps/download.py) | Daily Parquet by year, minutes by UTC day, keyed by `open_time` |

The `schedules` section sets the time, the target `job` and an optional `on_start` for startup. Internal jobs validate fixed batches in `steps[].settings.batch`. Remote jobs validate request arguments. Both use the same collection logic. The Step checks the targets and selects dates. Providers fetch data in memory. The archive writer uses [directory locks and atomic replacement](../../finance_mcp/core/files.py). An interrupted download waits for any active write before releasing its claim.

A failed startup collection records the error and waits for the next scheduled run. For a partial failure, inspect `metadata.completed` and `metadata.failures`. Successfully published data remains available.

A write replaces one file at a time. A long candle download saves batches of up to seven days. After an interruption, repeat the fixed range and let the writer merge it with saved rows.

## Embed providers in another application

```python
from finance_mcp.plugins.market.providers import binance, commodities
from finance_mcp.plugins.news.providers import cls, rolling
```

| Call | Result |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | CLS `items` and `next_cursor`. Use timezone-aware bounds. Start with `cursor=None` and commit the cursor with its items. |
| `await rolling.download("fed")` | The current Fed release window. Pass `"fomc_calendar"` for meeting dates. |
| `await binance.current_day("BTCUSDT")` | Today’s UTC+8 candle with `closed=False`. Its `close` is the latest price. For closed bars, call `binance.history("BTCUSDT", start, end, daily=False)` with timezone-aware bounds on whole minutes. Use Shanghai midnights for `daily=True`. The end is exclusive. |
| `await commodities.spot("XAU")` | A gold price snapshot. For daily metal history, pass a quota callback to `commodities.daily` that runs before each attempt. |

## Add a source

Keep requests and parsing in `providers/` and archive access in its `data/store.py`. Reuse the operations in `steps/`. List modules defining new backends in the owning plugin manifest and add provider references to the relevant steps.

Use one feed as a small review unit. Compare the [catalog](../../finance_mcp/plugins/news/resources/catalog.json), [provider](../../finance_mcp/plugins/news/providers/cls.py), [registered adapter](../../finance_mcp/plugins/news/components/cls.py) and [manifest](../../finance_mcp/plugins/news/plugin.yaml). Verify a duplicate poll, a correction and an upstream failure using mocked responses. Check the [replay result](replay.md) before changing receipt or cursor semantics.

```sh
python -m pytest tests/test_providers.py tests/test_news.py tests/test_plugins.py -q
```

[Development and tests](../../CONTRIBUTING.md) · [Job reference](tools.md) · [Documentation](index.md)
