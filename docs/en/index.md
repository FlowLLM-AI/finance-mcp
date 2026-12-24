# Finance MCP documentation

[中文](../zh/index.md)

A unified financial data infrastructure for AI agents.

New here? [Run your first query](quickstart.md). When `news_catalog` returns `answer.cls.history`, the service can list CLS. The first articles may still be downloading.

- [Get started](quickstart.md) Install the service and read the first five saved articles.
- [Data guides](sources.md) Find a feed or price series and check which dates it covers.
- [Tushare](tushare/overview.md) Download a trading day and verify its rows before analysis.
- [Downloads](downloads.md) Schedule a job or repair a missing interval.
- [API reference](api.md) Run the same query through CLI, MCP, HTTP or Python.
- [Developers](architecture.md) Trace a request or add a provider.

Before a backtest, check [what was visible at the time](field-notes.md). If two sources disagree, [find a matching Tushare case](tushare/pitfalls.md).

## Choose a dataset

| Question | Starting point | Check before using |
| --- | --- | --- |
| Which markets can I collect? | [Tushare’s 286 APIs](tushare/catalog.md) · [Market guides](tushare/overview.md) | 55 dedicated rules and 231 on-demand APIs. Check provider access |
| What was BTC’s closing price? | [BTC minutes and daily bars](klines.md) | Compare closed bars on the same clock |
| Why is yesterday’s price missing? | [WTI, gold and silver](commodities.md) | Check the observation date and history key |
| When was this news available? | [News revisions](news.md) · [Release calendars](calendars.md) | Separate scheduled time, publication and receipt |

## Start collecting

Follow the [quickstart](quickstart.md). Start the service in terminal A and run `finance-mcp news_catalog` in terminal B. Check credentials before starting the 19 default jobs.

- [Configure schedules](configuration.md) · [Tushare timeline](tushare/schedule.md) · [SSH maintenance](maintenance.md)
- [Inspect storage and retry gaps](workspace.md) · [Find Tushare partitions](tushare/workspace.md)
- [Install or generate an Agent Skill](agents.md) · [Look up a job](tools.md) · [Choose a client](api.md)

## Develop and contribute

Follow a request through the [application](architecture.md). See how manual and scheduled downloads share a rate limit in the [Tushare component](data.md).

You can also [contribute a field note](../../CONTRIBUTING.md) without writing code. [Return to the project](../../README.md).
