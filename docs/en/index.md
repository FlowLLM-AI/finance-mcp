# Finance MCP documentation

[中文](../zh/index.md)

A unified financial data infrastructure for AI agents.

Finance MCP saves news, calendars and prices in a workspace. Start with the [offline replay](replay.md) to see how corrections work, or [connect to your own archive](quickstart.md). The [catalog](sources.md) lists supported datasets. Run `finance-mcp help` to check which jobs this service exposes.

## Start with one question

| Goal | First action | What to look for |
| --- | --- | --- |
| Recover a 10:05 snapshot | [Run an offline replay](replay.md) | The correction at 10:09 stays out of the answer |
| Query my own archive | [Install and start a service](quickstart.md) | A catalog entry, a last successful poll and up to five saved headlines |
| Give an agent access | [Choose a client](api.md) and [install the Skill](agents.md) | Confirm that the agent preserves the reading position |
| Investigate a blank result | [Diagnose missing data](troubleshooting.md) | Identify the workspace, rights and time window before collecting again |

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

[Trace a record](lifecycle.md) from provider to archive and back to a client.

Follow a request through the [application](architecture.md). See how manual and scheduled downloads share a rate limit in the [Tushare component](data.md).

You can also [contribute a field note](../../CONTRIBUTING.md) without writing code.
