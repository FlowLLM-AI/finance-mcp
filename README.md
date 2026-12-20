<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="460"></a>
</h1>

<p align="center">
  <strong>One place for AI agents to find financial data, manage downloads and check how to use each dataset.</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/"><img src="https://img.shields.io/badge/Docs-008276?style=flat-square" alt="Documentation"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## Find data, from stocks to central bank releases

Explore [301 catalog entries](https://flowllm-ai.github.io/finance-mcp/docs/en/sources/). Tushare covers stocks, ETFs, indices, financial statements, macro data and more. Of its 287 API names, 55 have dedicated collection rules and 232 accept on-demand requests. Your account determines access. The catalog also includes five market datasets, seven news feeds and two calendars.

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="Tushare securities and macro data, crypto, commodities, news and calendars flow into local storage.">

| Data | Local files | Bundled Skill field notes |
| --- | --- | --- |
| [News](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) and [calendars](https://flowllm-ai.github.io/finance-mcp/docs/en/calendars/) | JSONL by receipt day | [Versions and cutoffs](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/news.md) |
| [BTC](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/), [WTI, gold and silver](https://flowllm-ai.github.io/finance-mcp/docs/en/commodities/) | Parquet by year or UTC day | [Dates and missing bars](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/market.md) |
| [Tushare](https://flowllm-ai.github.io/finance-mcp/docs/en/tushare/overview/) | Independent market partitions | [Permissions and coverage](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/tushare.md) |

## Manage downloads and check the results

- **Keep data current.** [19 schedules](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) share the same download logic as manual requests. Market calendars determine when Tushare jobs run.
- **Recover missing data.** [Inspect coverage](https://flowllm-ai.github.io/finance-mcp/docs/en/downloads/), retry missing BTC windows or reuse completed Tushare minute batches. A successful request alone cannot establish completeness.
- **Know what changed.** [Review versions](https://flowllm-ai.github.io/finance-mcp/docs/en/workspace/) before comparing prices. For backtests, use `as_of` to see the news version received by your cutoff.

## Give your agent field notes

The [bundled Skill](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) explains why an article can change after publication, when to read two UTC files and how duplicate minutes can hide gaps. The [generated guide](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) lists commands allowed for the current role. Keep both available to the agent.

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

**3. List sources in terminal B**

```sh
finance-mcp news_catalog
```

Look for `answer.cls.history`. You can list sources before the first download finishes. Then read saved articles.

```sh
finance-mcp news_read source=cls limit=5
```

This reads up to five saved articles. Before the first batch is saved, `answer.items` is `[]`. [More installation, startup and query examples](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/)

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

## Read saved articles from your client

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
| Manage a remote server | [SSH deployment and maintenance](https://flowllm-ai.github.io/finance-mcp/docs/en/maintenance/) |
| Add a data source | [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Tushare component](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) |

## 🤝 Contributing

[Open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) or [contribute a dataset, field note or code change](https://flowllm-ai.github.io/finance-mcp/contributing/). A reproducible observation about a single field is welcome on its own.

## 📄 License

Finance MCP is licensed under the [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
