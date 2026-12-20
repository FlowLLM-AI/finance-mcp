# Finance MCP documentation

[中文](../zh/index.md)

An MCP server for AI agents to collect and store financial data locally.

Follow the [three-step quickstart](quickstart.md) to install Finance MCP, run `finance-mcp start` in terminal A and read saved news with `finance-mcp cls_news_read limit=5` in terminal B. Each step includes a table of options and examples.

## Choose a guide

| I want to… | Start here |
| --- | --- |
| Collect Tushare data | [Guide](tushare/overview.md) · [Catalog](tushare/catalog.md) · [Schedule](tushare/schedule.md) |
| Choose a client | [Four interfaces](api.md) for the same news query using CLI, MCP, HTTP or the Python SDK |
| Connect an agent | [Generate, install and test a skill](agents.md) |
| See the latest headlines or resume reading | [CLS news](news.md) explains revisions, sorting and each reader’s position |
| Load a trading pair into pandas | [Binance minute candles](klines.md) covers closed minutes, UTC dates and overlapping downloads |
| Read field notes (in Chinese) | [News revisions and publication times](../../finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) · [Candle close times and UTC files](../../finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) |
| Check a field, default or error | [Job reference](tools.md) lists inputs, outputs and common failures |
| Keep my files current | [Configuration](configuration.md) covers schedules, workspaces, service access and shutdown |

## Develop and contribute

Follow a request through the [application](architecture.md). See how manual and scheduled downloads share a rate limit in the [Tushare component](data.md).

You can also [contribute a field note](../../CONTRIBUTING.md) without writing code. [Return to the project](../../README.md).
