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

**[Finance MCP](https://flowllm-ai.github.io/finance-mcp/)** is an open-source financial data service for AI agents and quantitative research. [Scheduled downloads](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) save news, economic calendars and market data locally. You and your agent can query the same archive through the CLI, MCP, HTTP or [Python](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) to replay news revisions and check market data for gaps.

We document issues found while collecting and verifying data in the **[Tushare field guide](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/)** (in Chinese). When we can reproduce an issue and establish where the check applies, we automate it. Search the [catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) by API name or case ID to investigate symbol changes, missing quotes and unusual trading volumes.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-catalog.svg" width="100%" alt="300 catalog entries. The 10:05 snapshot shows the original CLS bulletin. A BTC coverage check detects a missing 12:03 UTC bar.">

## ✨ Why Finance MCP?

**All 17 fifteen-minute bars were present, yet total volume was about 100 times too high.** In an archived file for `601328.SH` on June 14, 2024, dividing by 100 still left nine shares more than the daily total.

[Case T21](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/#t21-上海部分-15-分钟线的成交量放大约-100-倍) shows how we cross-checked one-minute, five-minute and daily records. For the affected instruments and dates, `tushare_coverage` now flags symbols whose 15-minute volumes do not add up to the daily total.

| What should you verify before a backtest? | How to check it with Finance MCP |
| --- | --- |
| Which headline was visible at 10:05? | [Replay by receipt time](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/). If the original arrived at 10:03 and the correction at 10:09, the 10:05 snapshot shows only the original. |
| Which stories have changed since my last read? | Resume `news_read_changes` from the saved cursor to [trace originals and corrections](https://flowllm-ai.github.io/finance-mcp/docs/en/lifecycle/) in receipt order. |
| Is the full day of minute bars present? | Use `market_coverage` to check each BTC timestamp. A duplicate can hide a missing minute even when a UTC day has 1,440 rows. |
| Can today’s ticker find past trades? | In [case T01](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/#t01-日线用新代码分钟线仍用旧代码), the daily file used `601360.SH` and the minute file used `601313.SH` for the same session. Check the symbol in use on the trading date to avoid losing a day of trades. |

## 📰 Latest updates

- **December 2026** · The [finance plugin](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/plugins/finance/plugin.yaml) in the source tree brings news, markets and Tushare together. One configuration selects all three.

## 🚀 Quick start

Use Python 3.11+ on Linux or macOS. Open two terminals in the same Python environment. For a first run without provider access, [replay a synthetic correction](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/) after installation.

### 1. Install Finance MCP

Choose one method in **terminal A**.

**From PyPI**

```sh
pip install finance-mcp
```

**From source**

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install .
```

Use [Docker Compose](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/#docker) to query the catalog and local archive with scheduled downloads off by default.

### 2. Start Finance MCP

**For local reads only**, run `finance-mcp run news_catalog` or `finance-mcp run news_read source=cls limit=5`. These commands read local files without starting a service.

**For automatic collection**, check [credentials and schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) first. The default service enables 19 schedules, contacts providers and writes to `.finance-mcp/resource/`. Tushare downloads consume the quota of the configured `TUSHARE_TOKEN`. Collection that requires a missing credential is skipped.

In **terminal A**, start the service and leave it running.

```sh
finance-mcp start
```

### 3. Verify the service

In **terminal B**, use the same directory and run `finance-mcp health_check`. Once `ready` is `true`, inspect the source catalog. The default address is `http://127.0.0.1:8080`.

```sh
finance-mcp news_catalog --json
```

Look for `answer.cls`. A new workspace can show this excerpt before the first poll completes.

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news", "last_success": null }
  }
}
```

The collector checks CLS every five minutes. `history` describes the source’s ability to fetch older articles. `last_success` records when a poll last succeeded, even if it returned no articles.

### 5-minute demo · Check what your agent could have known

**1. Read the latest saved headlines** in terminal B.

```sh
finance-mcp news_read source=cls limit=5
```

Look for up to five articles in `items`. This read leaves subscription cursors unchanged. If the list is empty, [check the last collection](https://flowllm-ai.github.io/finance-mcp/docs/en/troubleshooting/) before requesting more data.

**2. Move the cutoff.** Imagine a story published at 10:00, first received at 10:03 and corrected at 10:09. Use the [offline replay](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/) to reproduce these results with two synthetic records. All times below are UTC+8.

| Cutoff | Result | Evidence |
| --- | --- | --- |
| 10:02 | `insufficient_history` | No receipt yet |
| 10:05 | `Original` | The first copy arrived at 10:03 |
| 10:10 | `Correction` | The update arrived at 10:09 |

**3. Follow the revisions.** The replay returns `20261215:1` for the original and `20261215:2` for the correction. Save `next_cursor` after processing a page to [resume from that point](https://flowllm-ai.github.io/finance-mcp/docs/en/news/).

In terminal B, read the first two revisions in your own archive using an explicit cursor. This leaves any named subscriber’s position unchanged.

```sh
finance-mcp news_read_changes source=cls 'cursor=""' limit=2
```

## 🔌 Connect your agent

Install the [English Skill](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) or the [Chinese Skill](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) as `finance-mcp/SKILL.md` in your agent’s skills directory. Reload the Skill and [configure one connection](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/).

| Connection | How to verify it |
| --- | --- |
| CLI | Run `finance-mcp health_check` in the agent’s terminal |
| MCP | Connect to `http://127.0.0.1:8080/mcp` and call `news_read` with `{"source":"cls","limit":5}` |

> Show the five latest saved CLS headlines with publication times and source links. Keep my reading position. If the archive is empty, say so.

Check that the agent used `news_read`. Compare the result with the terminal output. [Compare all four clients](https://flowllm-ai.github.io/finance-mcp/#examples) · [API examples](https://flowllm-ai.github.io/finance-mcp/docs/en/api/)

## 🔎 How Finance MCP works

### Select the right source

Start with the [300 catalog entries](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/). The [finance manifest](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/plugins/finance/plugin.yaml) connects each job to its data source and schedule.

| Data | Examples | Check first |
| --- | --- | --- |
| [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) and [release calendars](https://flowllm-ai.github.io/finance-mcp/docs/en/calendars/) | `cls`, `fed`, `fomc_calendar` | A scheduled release date alone cannot establish when a story became available |
| [Bitcoin](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | `binance_1min`, `binance_daily` | Minute partitions use UTC. Daily bars use Shanghai time |
| [Oil and metals](https://flowllm-ai.github.io/finance-mcp/docs/en/commodities/) | `wti_daily`, `metals_spot`, `metals_daily` | WTI uses observation dates. Daily metal prices require `GOLD_API_KEY` |
| [Tushare](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/catalog/) | `daily`, `fund_daily`, `cn_cpi` | Access depends on your account and each dataset’s trading date or reporting period |

### Detect and repair a gap

A full UTC day of BTC minute data has 1,440 closed bars. One duplicate can hide a missing minute in a row count. Check the timestamps, repair the day and repeat the check.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-repair.svg" width="100%" alt="The 12:03 UTC bar is missing. Retry that day and verify 1,440 distinct minutes.">

<details>
<summary>Check a completed BTC day and retry a missing minute</summary>

The end date is exclusive. Inspect `complete` and `days`.

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

For a gap, save the [operator configuration](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml) as `operations.yaml` and retain only the `market_download` override. Run the following command in the service’s launch directory. It contacts Binance and merges overlapping bars by `open_time`. Repeat the coverage check above.

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

For seven days of Shanghai-time bars, query the separately collected daily series.

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

</details>

### Reconstruct the record at a cutoff

A backfill today can recover a story’s text. Only a recorded receipt can establish when that version reached this archive.

<img src="https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/readme-skill.svg" width="100%" alt="Use the 10:03 version for a 10:05 query. The correction arrived at 10:09.">

<details>
<summary>Read the 10:05 snapshot from a workspace with saved CLS revisions</summary>

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

This query keeps the reader position. An empty date range and a lack of recorded history have [different meanings](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/).

</details>

<details>
<summary>Verify a daily Tushare partition against the trading calendar</summary>

Use a completed trading date. Save the [operator configuration](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml) as `operations.yaml` and retain only the Tushare overrides needed below. Set `TUSHARE_TOKEN` on the server and the same `FINANCE_MCP_TOKEN` in both terminals. Any holder of the service token can call all published jobs.

Stop your previous service, then run `finance-mcp start config=operations.yaml` in terminal A. These downloads use account quota. In terminal B, run the checks below.

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

A true `complete` confirms the checksum and absence of flagged key conflicts. Check the trading date, symbol list and row count separately. [Tushare first query](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/)

</details>

When finished, check and stop your service from its launch directory.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## 🤝 Community and contributing

Found a late correction, a gap or a surprising unit? [Share a reproducible field note](https://flowllm-ai.github.io/finance-mcp/contributing/) with the source, date, time zone, query and expected result. Remove credentials and private data before you [open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose).

## 📚 Documentation

| Goal | Guides |
| --- | --- |
| Make a first query | [Overview](https://flowllm-ai.github.io/finance-mcp/docs/en/) · [Installation](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) · [Offline replay](https://flowllm-ai.github.io/finance-mcp/docs/en/replay/) |
| Interpret a record | [Catalog](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/) · [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) · [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) · [BTC](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) |
| Work with Tushare | [Field guide (Chinese)](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/) · [First query](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) · [Schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/schedule/) · [Live minutes](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/realtime/) · [Revisions](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/storage/) |
| Operate a collector | [Recovery](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/) · [Configuration](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) · [Workspace](https://flowllm-ai.github.io/finance-mcp/docs/en/workspace/) · [Deployment](https://flowllm-ai.github.io/finance-mcp/docs/en/maintenance/) |
| Extend the system | [Job reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Clients](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Python data access](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) |

## 👥 Contributors

Thanks to everyone who [contributes code, documentation and real-world data checks](https://github.com/FlowLLM-AI/finance-mcp/graphs/contributors).

## ⚖️ License

Finance MCP is licensed under the [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
