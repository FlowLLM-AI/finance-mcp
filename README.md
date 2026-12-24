<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/"><img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="599"></a>
</h1>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/python-3.11%2B-blue?logo=python&amp;logoColor=white" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/badge/PyPI-finance--mcp-3775A9?logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp" alt="Monthly downloads"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github" alt="Commit activity"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-black" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/sources/"><img src="https://img.shields.io/badge/-Catalog-1674bd?logo=databricks&amp;logoColor=white" alt="Catalog"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/"><img src="https://img.shields.io/badge/-Downloads-00877d?logo=icloud&amp;logoColor=white" alt="Downloads"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/agents/"><img src="https://img.shields.io/badge/-Agent_Skill-6753d5?logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/-Quickstart-204574?logo=readthedocs&amp;logoColor=white" alt="Quickstart"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-Click-yellow" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/Chinese-Click-orange" alt="简体中文"></a>
</p>

<p align="center">
  <strong>A unified financial data infrastructure for AI agents.</strong>
</p>

## What is Finance MCP?

Finance MCP is an open-source service that collects financial news, release calendars and market prices on a schedule. You and your agents can query the same local archive through the CLI, HTTP, MCP or the Python SDK.

To replay the market at 10:05, start with the headlines received by then and check the minute bars for the stocks involved. Finance MCP keeps news revisions and helps you identify missing bars by symbol and time.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-catalog.svg" width="100%" alt="286 Tushare APIs, five price datasets, seven news feeds and two calendars.">

## Why use Finance MCP?

- **Find the right source.** Search the [300 catalog entries](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) by instrument, institution or API name. Check update intervals, time zones and access requirements.
- **Spot gaps.** [Check downloads](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) for missing BTC minutes. Resume interrupted Tushare minute downloads using batches that pass validation again.
- **Turn data issues into automated checks.** Some complete sets of 15-minute bars overstated volume about 100-fold. Finance MCP checks those sessions against daily totals. The [field guide](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/pitfalls/) documents examples, evidence and limits.
- **Give agents context.** The bundled [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) explains how to query and verify data. The [field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) walk through revisions, trading days and backtest cutoffs.

## 📰 What’s new

**Tushare**　[Historical bars](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/stocks/) keep the symbol traded on that date. [Live queries](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/realtime/) can include repairs or list securities traded through a given minute. [Auction views](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/storage/) classify quotes using the stock and ETF rosters.

## 🚀 Quickstart

### Install

Finance MCP uses FlowLLM 0.4.6 and runs on Linux or macOS with Python 3.11+. For the latest published release, run `python -m pip install finance-mcp`. To try this checkout, run the following from the repository root.

```sh
python -m pip install .
```

### Terminal A · Start the service and leave it running

All 19 schedules are enabled by default. Startup contacts providers and writes to `.finance-mcp/resource/`. Tushare uses the quota of the configured `TUSHARE_TOKEN`. Jobs that need a missing provider key skip the affected collection. [Configure access and schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) before starting.

```sh
finance-mcp start
```

### Terminal B · Check the catalog and read five headlines

Activate the same Python environment. The CLI connects to `http://127.0.0.1:8080` by default. You can query the catalog before the first download finishes.

```sh
finance-mcp news_catalog
```

**Sample response**　The `answer.cls` entry shows a five-minute polling interval and support for historical downloads.

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news" }
  }
}
```

```sh
finance-mcp news_read source=cls limit=5
```

Look in `answer.items` for up to five saved headlines. The list may be empty before the first download finishes. Omitting `consumer` preserves your reading position.

[Full quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Ports and authentication](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/)

## 🤝 Connect your agent

Save the [English SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) as `finance-mcp/SKILL.md` in your agent’s skills directory. The [Chinese edition](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) uses the same name. Install one edition and reload the agent’s skills.

Keep the service running and run `finance-mcp health_check` in your agent’s terminal. Once `answer.ready` is `true`, try this prompt in a new session.

> Use Finance MCP to show the five latest saved CLS headlines with publication times and source links. Keep my reading position. Tell me if the archive is empty.

For MCP, connect to `http://127.0.0.1:8080/mcp` and call `news_read` with `{"source":"cls","limit":5}`.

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
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"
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

## 🔎 How does Finance MCP work?

### 1. Choose a source

| What you need | Try these names in the [catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) | Before you download |
| --- | --- | --- |
| [Stocks, ETFs and indices](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) | `daily` · `fund_daily` · `index_weight` · `hk_daily` · `us_daily` | Check the market calendar and the security list for that date. |
| [Macro data, rates and filings](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/catalog/) | `cn_cpi` · `cn_gdp` · `shibor` · `anns_d` | Match each API’s date or reporting period to your question. |
| [Bitcoin](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | `binance_1min` · `binance_daily` | Minute files use UTC. Official daily bars use Shanghai time. |
| [Oil, gold and silver](https://flowllm-ai.github.io/finance-mcp/docs/en/commodities/) | `wti_daily` · `metals_daily` · `metals_spot` | WTI uses observation dates. Gold and silver snapshots need no key. Daily bars require `GOLD_API_KEY`. |
| [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) and [calendars](https://flowllm-ai.github.io/finance-mcp/docs/en/calendars/) | `cls` · `fed` · `nbs_calendar` · `fomc_calendar` | A planned date does not confirm publication. Of the seven news feeds, only CLS accepts historical date ranges. |

**Tushare accounts for 286 API names.** 55 have dedicated collection rules and 231 take parameters on demand. The [API catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/catalog/) lists definitions. Access depends on your account.

### 2. Schedule downloads and check for gaps

[19 scheduled jobs](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) keep the local workspace up to date. Six cover news, calendars and markets. The other 13 follow [Tushare market schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/schedule/). Manual and scheduled Tushare downloads share the account rate limit within a workspace.

**Example · One missing BTC minute.** A complete UTC day has 1,440 closed bars. Retry the affected date and verify the timestamps again. Overlapping downloads merge on `open_time`.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-repair.svg" width="100%" alt="The 12:03 UTC bar is missing. Retry that day and verify 1,440 distinct minutes.">

<details>
<summary>Check a BTC day, fill a gap and verify again</summary>

Choose a completed UTC date. The end date is exclusive.

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

If `answer.complete` is false, inspect `answer.days`. Run this local download in the service launch directory, then repeat the coverage check. It contacts Binance.

```sh
finance-mcp run market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

For the last seven days of Beijing-time bars, read the separately downloaded `binance_daily` dataset.

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

[Download management](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) · [Find local files](https://flowllm-ai.github.io/finance-mcp/docs/en/workspace/)

</details>

### 3. Replay only what was visible at the time

**Could a 10:05 backtest use the corrected headline?** The original arrived at 10:03 and the correction at 10:09. With `as_of` set to 10:05, only the original was available.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-skill.svg" width="100%" alt="Use the 10:03 version for a 10:05 query. The correction arrived at 10:09.">

<details>
<summary>Query CLS as of 10:05 without moving a cursor</summary>

Choose a date with local revision history. A later backfill cannot establish which text was visible at the original cutoff.

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

</details>

### 4. Verify symbols and trading dates

A duplicate bar can hide a missing minute in the row count. Check each Shanghai and Shenzhen symbol and timestamp per session. For symbol changes, inspect `raw_missing` for displaced symbols and `aliases` for their historical counterparts.

<details>
<summary>Download and verify daily A-share prices from Tushare</summary>

Set the provider key `TUSHARE_TOKEN` on the server and [configure the same service token](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) (`FLOWLLM_TOKEN`) in both terminals. Restart the service if already running. Replace all three occurrences of `20261218` with the same completed session. Downloads use provider quota.

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

A true `complete` means the file passed its checksum check and has no flagged key conflicts. Verify the date, row count and symbols separately. [Tushare guide](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/)

</details>

### Check status and stop the service

If you started this service, check or stop it from the same launch directory. Repeat `workspace.root=…` if you changed it.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## 🤝 Community and contributions

Found an unexpected value or a late correction? [Contribute a field note](https://flowllm-ai.github.io/finance-mcp/contributing/) with the dataset, date, expected result and what you observed. Data sources and code changes are welcome too.

[Report an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)

## 📚 Documentation

| Tab | Guides |
| --- | --- |
| Get started | [Overview](https://flowllm-ai.github.io/finance-mcp/docs/en/) · [Quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) |
| Data guides | [Catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) · [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) · [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) · [BTC](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) |
| Tushare | [First query](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) · [Schedule](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/schedule/) · [Live minutes](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/realtime/) · [Revisions](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/storage/) |
| Downloads | [Recovery](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) · [Configuration](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) · [Workspace](https://flowllm-ai.github.io/finance-mcp/docs/en/workspace/) · [SSH deployment](https://flowllm-ai.github.io/finance-mcp/docs/en/maintenance/) |
| API reference | [Clients](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Jobs and parameters](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) |
| Developers | [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Tushare component](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) · [Contributing](https://flowllm-ai.github.io/finance-mcp/contributing/) |

## ⚖️ License

Finance MCP is licensed under the [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
