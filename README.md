<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="460"></a>
</h1>

<p align="center">
  <strong>An MCP server for AI agents to collect and store financial data locally.</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="Monthly downloads"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Monthly commits"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/"><img src="https://img.shields.io/badge/Docs-008276?style=flat-square" alt="Documentation"></a>
  <a href="https://deepwiki.com/FlowLLM-AI/finance-mcp"><img src="https://img.shields.io/badge/DeepWiki-Ask_Devin-152E57?style=flat-square&amp;logo=readme&amp;logoColor=white" alt="Ask DeepWiki about Finance MCP"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## 📊 What is Finance MCP?

Collect **news and release calendars**, **Binance minute and daily candles**, and **WTI prices**. Finance MCP stores them under `.finance-mcp/resource/` on the server. Resume news after a restart with the same `consumer` name. Tushare keeps its own jobs and directory.

The development build adds [historical and live Tushare data](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/), scheduled collection, partition verification and local queries. Install from source.

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="An AI agent calls Finance MCP via CLI, MCP, HTTP or the Python SDK. CLS news and Binance candles are available. Tushare access depends on account permissions. The Data Pitfalls Guide explains news revisions and UTC day boundaries.">

| Dataset | Local storage | Notes from the built-in skill (in Chinese) |
| --- | --- | --- |
| [News and calendars](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) | One JSONL file per Shanghai calendar day | [How news revisions can affect a backtest](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/news.md) |
| [Market data](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | Daily Parquet by year, minutes by UTC day | [Why one Shanghai day spans two files](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/market.md) |

## 🚀 Quickstart

Open two terminals on Linux or macOS and use the same Python 3.11+ environment in both.

**1. Install this revision from the repository root**

```sh
python -m pip install .
```

**2. Start the service in terminal A and leave it running**

All 19 schedules are enabled. Startup collects news, calendars and market data. Daily metals require `GOLD_API_KEY`. Scheduled Tushare requests use quota for `TUSHARE_TOKEN`. Missing credentials skip the corresponding collection.

```sh
finance-mcp start
```

**3. Read saved news in terminal B**

```sh
finance-mcp news_read source=cls limit=5
```

This reads up to five saved articles. Before the first batch is saved, `answer.items` is `[]`. [More installation, startup and query examples](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/)

## 🔌 Four ways to call the app

All four examples read up to five saved articles without advancing a cursor. CLI and HTTP return the full JSON response with articles in `answer.items`. The MCP and Python SDK examples print `answer`, which looks like `{'items': []}` before the first batch is saved.

CLI, HTTP and MCP use the service in terminal A. To refresh manually, run `finance-mcp start job=news_download 'sources=["cls"]'` first.

### CLI

```sh
finance-mcp news_read source=cls limit=5
```

### HTTP

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/news_read"
```

### MCP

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

### Python SDK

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

[API details and more examples](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Startup options and authentication](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/)

## 📥 Download news and market data

Run these local jobs in the server launch directory. To trigger downloads remotely, configure `FLOWLLM_TOKEN` on both ends.

```sh
finance-mcp start job=news_download 'sources=["cls"]'
finance-mcp news_read source=cls limit=5
finance-mcp start job=market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
```

News is in `answer.items`. Each market download result lists counts and changed files relative to `.finance-mcp/resource/market/`. Check minute gaps with `market_coverage`.

## 🤖 Generate an agent skill

With the service running, use terminal B to save a guide. Copy the `.finance-mcp/generated-skills/finance-mcp/` folder to your agent’s skills directory and give it CLI or MCP access.

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> Download the latest CLS news. Summarize five articles with timestamps and source links. Keep my reading position unchanged.

The guide lists CLI commands and MCP tools visible to the caller. See the [bundled skill and field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) for revisions, cursors and day boundaries. Omit `consumer` to preserve the reading position.

## 🛑 Check status and stop

Run these from the service launch directory. Repeat `workspace_dir=…` if you changed the workspace.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

For a one-off local run, use `finance-mcp start job=news_read source=cls limit=5`. The `start job=…` form runs in the current process and exits without contacting the service.

## 📚 Documentation

| Goal | Guide |
| --- | --- |
| Start the service | [Quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [CLI, MCP, HTTP and Python examples](https://flowllm-ai.github.io/finance-mcp/#examples) |
| Connect a client | [Four interfaces](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Generate a skill and connect an agent](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) |
| Work with saved data | [CLS news and cursors](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) · [Binance candles and UTC days](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) |
| Configure access and schedules | [Job parameters and results](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Scheduling and access](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) |
| Add a data source | [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Tushare component](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) |

## 🤝 Contributing

[Open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) or [contribute a dataset, field note or code change](https://flowllm-ai.github.io/finance-mcp/contributing/). A reproducible observation about a single field is welcome on its own.

## 📄 License

Finance MCP is licensed under the [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
