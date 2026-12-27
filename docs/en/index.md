# Finance MCP documentation

[中文](../zh/index.md)

A unified financial data infrastructure for AI agents.

Start with the [first query](quickstart.md). If you already have a running service, [connect an agent](agents.md) or [choose a client](api.md).

Search the [catalog](sources.md) by instrument, provider or API. Before a backtest, check [what was visible at the time](field-notes.md). If two sources disagree, [find a matching Tushare case](tushare/pitfalls.md).

## Choose a dataset

| Question | Starting point | Check before using |
| --- | --- | --- |
| Which markets can I collect? | [Tushare’s 286 APIs](tushare/catalog.md) · [Market guides](tushare/overview.md) | 55 dedicated rules and 231 on-demand APIs. Check provider access |
| What was BTC’s closing price? | [BTC minutes and daily bars](klines.md) | Compare closed bars on the same clock |
| Why is yesterday’s price missing? | [WTI, gold and silver](commodities.md) | Check the observation date and history key |
| When was this news available? | [News revisions](news.md) · [Release calendars](calendars.md) | Separate scheduled time, publication and receipt |

## Collection and maintenance

- Before startup, [choose plugins and check access and quotas](configuration.md). Review the [Tushare timeline](tushare/schedule.md).
- If data is missing, [inspect the workspace](workspace.md), [locate Tushare partitions](tushare/workspace.md) and [repair gaps](downloads.md).
- Check parameters in the [job reference](tools.md). For remote installation, verification and updates, see [SSH maintenance](maintenance.md).

## Develop and contribute

Follow a request through the [application](architecture.md). See how manual and scheduled downloads share a rate limit in the [Tushare component](data.md).

You can also [contribute a field note](../../CONTRIBUTING.md) without writing code. [Return to the project](../../README.md).
