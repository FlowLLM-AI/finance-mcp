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

## 💡 What is Finance MCP?

**What could your agent have known at 10:05?** A bulletin was published at 10:00, reached your archive at 10:03 and was corrected at 10:09. A replay at 10:05 shows the original. A subscriber following changes receives both versions in order.

**Finance MCP** collects financial news, release calendars and market data on a schedule. It keeps the records locally so you can check what arrived, when it arrived and which observations are missing. People and agents can query the same archive through CLI, HTTP, MCP or Python.

[Try the offline replay](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/) · [Start a service](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Trace a record](https://flowllm-ai.github.io/finance-mcp/docs/en/lifecycle/)

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-catalog.svg" width="100%" alt="300 catalog entries. The 10:05 snapshot shows the original CLS bulletin. A BTC coverage check detects a missing 12:03 UTC bar.">

## ✨ Why use Finance MCP?

| Question | What to check |
| --- | --- |
| Which feed covers my instrument? | Search the [300 catalog entries](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) by symbol, institution or API name. Check frequency, time zone and permissions. |
| Did a download finish? | [Check coverage](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) for missing BTC minutes. Resume a Tushare minute download from verified batches. |
| Can a complete day still be wrong? | Some 15-minute bars overstated volume about 100-fold. Finance MCP checks session totals against daily data. See the [samples and limits](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/pitfalls/). |
| How can an agent verify an answer? | The [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) guides queries and checks. [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) explain revisions, trading dates and backtest cutoffs. |

## 📰 What’s new

**Tushare**　[Historical bars](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/stocks/) keep the symbol traded on that date. [Live queries](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/realtime/) can include repairs or list securities traded through a given minute. [Auction views](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/storage/) classify quotes using the stock and ETF rosters.

## 🚀 Quick start

Use Python 3.11+ on Linux or macOS. Open two terminals in the same Python environment.

### 1. Install Finance MCP

Choose one method in terminal A. Both install the news, market and Tushare plugins and `reme-app`.

**Install from PyPI**

```sh
pip install finance-mcp
```

**Install from source**

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install .
```

### 2. Start the service in terminal A

All 19 schedules are enabled by default. Startup contacts providers and writes to `.finance-mcp/resource/`. Tushare uses the quota of the configured `TUSHARE_TOKEN`. Jobs that need a missing provider key skip the affected collection. [Configure access and schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) before starting.

One package provides three independent plugins. To start only the news feeds and calendars, use `finance-mcp start 'plugins=["finance-news"]'`. Run `finance-mcp config check` for an offline preflight.

```sh
finance-mcp start
```

Leave terminal A running.

### 3. Verify the service in terminal B

From the same directory, run `finance-mcp health_check` and look for `"ready": true`. The CLI connects to `http://127.0.0.1:8080` by default. The catalog is available before the first download finishes.

```sh
finance-mcp news_catalog --json
```

**Sample response with `--json`**　This excerpt is from a new workspace. The CLI normally prints only `answer`. The `cls` entry shows a five-minute polling interval and support for historical downloads.

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news", "last_success": null }
  }
}
```

### Try it · Read five CLS headlines

```sh
finance-mcp news_read source=cls limit=5
```

Expect up to five saved articles in `items`. If it is empty, inspect `answer.cls.last_success` in the catalog response. A null value means no successful collection was recorded. A timestamp can also describe a poll that returned zero articles. [Diagnose an empty result](https://flowllm-ai.github.io/finance-mcp/docs/en/troubleshooting/) before requesting another download.

This query preserves the reading position. If you continue to the agent example, leave terminal A running. Otherwise run `finance-mcp daemon stop` in the launch directory. For every revision see [`news_read_changes`](https://flowllm-ai.github.io/finance-mcp/docs/en/news/).

[Full quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Ports and authentication](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/)

## 🤝 Connect your agent

Save the [English SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) as `finance-mcp/SKILL.md` in your agent’s skills directory. The [Chinese edition](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) uses the same name. Install one edition and reload the agent’s skills.

Keep the service running and run `finance-mcp health_check` in your agent’s terminal. Once `ready` is `true`, try this prompt in a new session.

> Use Finance MCP to show the five latest saved CLS headlines with publication times and source links. Keep my reading position. Tell me if the archive is empty.

For MCP, connect to `http://127.0.0.1:8080/mcp` and call `news_read` with `{"source":"cls","limit":5}`.

The CLI normally reads the server’s files over HTTP. MCP uses the same workspace. The Python SDK and `finance-mcp run` use local files. Check the workspace before filling gaps on a different machine.

[Compare the four clients](https://flowllm-ai.github.io/finance-mcp/#examples) · [API reference](https://flowllm-ai.github.io/finance-mcp/docs/en/api/)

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

If `complete` is false, inspect `days`. Save the [operator example](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml) as `operations.yaml` with only `market_download` enabled. Run this local download in the launch directory, then repeat the coverage check. It contacts Binance.

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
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

Save the [operator example](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml) as `operations.yaml` and retain only the Tushare operations below. Set `TUSHARE_TOKEN` on the server and the same `FINANCE_MCP_TOKEN` in both terminals. If your previous service is still running, stop it with `finance-mcp daemon stop` in its original directory. Start the new configuration with `finance-mcp start config=operations.yaml`. Use a completed trading date throughout. Downloads consume quota.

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
