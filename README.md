<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/"><img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="394"></a>
</h1>

<p align="center">
  <strong>One place for AI agents to find financial data, manage downloads and check how to use each dataset.</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-2577bd?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI version"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?label=&amp;style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="Monthly downloads"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github&amp;logoColor=white" alt="GitHub monthly commits"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/-Apache--2.0-2577bd?style=flat-square&amp;logo=apache&amp;logoColor=white" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/sources/"><img src="https://img.shields.io/badge/-Catalog-077ba2?style=flat-square&amp;logo=databricks&amp;logoColor=white" alt="Catalog"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/"><img src="https://img.shields.io/badge/-Downloads-00877d?style=flat-square&amp;logo=icloud&amp;logoColor=white" alt="Downloads"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/agents/"><img src="https://img.shields.io/badge/-Agent_Skill-6753d5?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/-Quickstart-204574?style=flat-square&amp;logo=readthedocs&amp;logoColor=white" alt="Quickstart"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/-English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-df8014?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## Explore 301 financial data entries

Find a stock price, check the time of a central bank announcement or retrieve the BTC close. Finance MCP manages local copies and gives agents the [field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) they need to interpret them.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-catalog.svg" width="100%" alt="287 Tushare APIs, five price datasets, seven news feeds and two calendars.">

| What you need | Try these names in the [catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) | Before you download |
| --- | --- | --- |
| [Stocks, ETFs and indices](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) | `daily` · `fund_daily` · `index_weight` · `hk_daily` · `us_daily` | Check the market calendar and the security list for that date. |
| [Macro data, rates and filings](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/catalog/) | `cn_cpi` · `cn_gdp` · `shibor` · `anns_d` | Match each API’s date or reporting period to your question. |
| [Bitcoin](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | `binance_1min` · `binance_daily` | Minute files use UTC. Official daily bars use Shanghai time. |
| [Oil, gold and silver](https://flowllm-ai.github.io/finance-mcp/docs/en/commodities/) | `wti_daily` · `metals_daily` · `metals_spot` | WTI uses observation dates. Gold and silver snapshots need no key. Daily bars require `GOLD_API_KEY`. |
| [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) and [calendars](https://flowllm-ai.github.io/finance-mcp/docs/en/calendars/) | `cls` · `fed` · `nbs_calendar` · `fomc_calendar` | A planned date does not confirm publication. Of the seven news feeds, only CLS accepts historical date ranges. |

**Tushare accounts for 287 API names.** 55 have dedicated collection rules and 232 take parameters on demand. The [API catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/catalog/) lists definitions. Access depends on your account.

## Keep downloads complete and reproducible

[19 scheduled jobs](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) keep the local workspace up to date. Six cover news, calendars and markets. The other 13 follow [Tushare market schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/schedule/). Manual and scheduled Tushare downloads share the account rate limit within a workspace.

**Example · One missing BTC minute.** A complete UTC day has 1,440 closed bars. Retry the affected date and verify the timestamps again. Overlapping downloads merge on `open_time`.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-repair.svg" width="100%" alt="The 12:03 UTC bar is missing. Retry that day and verify 1,440 distinct minutes.">

- **Resume interrupted work.** [Tushare minute downloads](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/stocks/) can reuse completed batches. Check `metadata.failures` before retrying.
- **Inspect what changed.** News is stored as JSONL and market data as Parquet. Keep the query and [partition revision](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/storage/) for a repeatable read while that version is retained.
- **Check the right unit.** For mainland stocks, verify each symbol and minute on each trading day. A duplicate can hide a missing timestamp.

## Query data with the Agent Skill

Save the [bilingual SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) under `finance-mcp/` in the agent’s skills directory. It shows how to find, read and download data with the CLI and how to map a command to MCP.

**Could a 10:05 backtest use the corrected headline?** The original arrived at 10:03 and the correction at 10:09. With `as_of` set to 10:05, only the original was available.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-skill.svg" width="100%" alt="Use the 10:03 version for a 10:05 query. The correction arrived at 10:09.">

| Field note | What the agent should check |
| --- | --- |
| [News revisions](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) | Use the time a revision was received. Omit `consumer` for a historical query that preserves the reader’s position. |
| [BTC close times](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | A Shanghai calendar day crosses two UTC files. Compare two closed daily bars for yesterday’s return. |
| [Tushare coverage](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) | Check `missing` for real-time windows and `partition.status` for conflicts before joining tables. |

The [generated command guide](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) lists actions allowed for the current role. Regenerate it when permissions change.

## Quickstart

Use the same Python 3.11+ environment in two terminals on Linux or macOS. Run these commands from the repository root.

**1. Install from source**

```sh
python -m pip install .
```

**2. Start the service in terminal A**

All 19 schedules are enabled by default. Startup contacts providers and writes to `.finance-mcp/resource/`. Tushare uses the quota of the configured `TUSHARE_TOKEN`. Jobs that need a missing provider key skip the affected collection. [Configure access and schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) before starting.

```sh
finance-mcp start
```

**3. Check the catalog in terminal B**

```sh
finance-mcp news_catalog
```

Look for `answer.cls.history`. This works before the first article arrives. Use `finance-mcp market_catalog` for prices and `finance-mcp tushare_catalog` for Tushare.

```sh
finance-mcp news_read source=cls limit=5
```

This returns up to five saved headlines. An empty `answer.items` can mean the first batch has yet to arrive. [Full quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/)

## Try a workflow

<details>
<summary>Download and verify daily A-share prices from Tushare</summary>

Set `TUSHARE_TOKEN` on the server. Replace all three occurrences of `20261218` with the same completed trading day. Downloads count against your quota.

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

A true `complete` means the file passed its checksum check and has no flagged key conflicts. Verify the date, row count and symbols separately. [Tushare guide](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/)

</details>

<details>
<summary>Check a BTC day, fill a gap and verify again</summary>

Choose a completed UTC date. The end date is exclusive.

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

If `answer.complete` is false, inspect `answer.days`. Run this local download in the service launch directory, then repeat the coverage check. It contacts Binance.

```sh
finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

For the last seven days of Beijing-time bars, read the separately downloaded `binance_daily` dataset.

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

[Download management](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) · [Find local files](https://flowllm-ai.github.io/finance-mcp/docs/en/workspace/)

</details>

<details>
<summary>Query CLS as of 10:05 without moving a cursor</summary>

Choose a date with local revision history. A later backfill cannot establish which text was visible at the original cutoff.

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

</details>

<details>
<summary>Generate a guide for the current role</summary>

In terminal B, select `language=en` or `language=zh`. Omit it to use the server’s `skill.language` setting (default `en`). Save the generated guide separately from the bundled Skill.

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

</details>

<details>
<summary>Read five headlines with CLI, HTTP, MCP or the Python SDK</summary>

CLI, HTTP and MCP use the running service. The SDK reads the local workspace directly. None of these examples advances a cursor.

**CLI**

```sh
finance-mcp news_read source=cls limit=5
```

**HTTP**

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/news_read"
```

**MCP**

Call `news_read` over Streamable HTTP. In an existing MCP client, pass `{"source":"cls","limit":5}` as the tool arguments.

```python
import asyncio
import os
from fastmcp import Client

async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        result = await client.call_tool("news_read", {"source": "cls", "limit": 5})
        print(result.structured_content["answer"])

asyncio.run(main())
```

**Python SDK**

Call the app in process without a server or token. Run from the server’s launch directory to read the same `.finance-mcp/` workspace.

```python
import asyncio
from finance_mcp import FinanceMcpApp

async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        print(result.answer)

asyncio.run(main())
```

[Compare the four clients](https://flowllm-ai.github.io/finance-mcp/#examples) · [API reference](https://flowllm-ai.github.io/finance-mcp/docs/en/api/)

</details>

If you started this service, check or stop it from the same launch directory. Repeat `workspace_dir=…` if you changed it.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## Documentation and contributions

[Documentation](https://flowllm-ai.github.io/finance-mcp/docs/en/) · [Job reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [SSH deployment](https://flowllm-ai.github.io/finance-mcp/docs/en/maintenance/) · [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Tushare component](https://flowllm-ai.github.io/finance-mcp/docs/en/data/)

Found an unexpected value or a late correction? [Contribute a field note](https://flowllm-ai.github.io/finance-mcp/contributing/) with the dataset, date, expected result and what you observed. Data sources and code changes are welcome too.

[Report an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) · [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE)
