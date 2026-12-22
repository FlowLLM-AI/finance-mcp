# Finance MCP documentation

[中文](../zh/index.md)

A unified financial data infrastructure for AI agents.

- [Find data](sources.md) Search 301 entries by instrument, provider or API name.
- [Manage downloads](downloads.md) Schedule updates, inspect missing dates and resume work.
- [Interpret the data](field-notes.md) Check revisions, time zones and coverage before analysis.
- [Investigate anomalies](tushare/pitfalls.md) Check identifiers, volume, nulls and conflicts against real cases.

## Choose a dataset

| Question | Starting point | Check before using |
| --- | --- | --- |
| Which markets can I collect? | [Tushare’s 287 APIs](tushare/catalog.md) · [Market guides](tushare/overview.md) | 55 dedicated rules and 232 on-demand APIs. Check provider access |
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
