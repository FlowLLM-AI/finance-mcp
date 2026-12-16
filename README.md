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
  <a href="https://flowllm-ai.github.io/finance-mcp/contributing/#clone-badge"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/clones.svg" alt="GitHub clones in the last 14 days"></a>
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

Download **CLS news** and **Binance one-minute spot candles** on demand or on a schedule. Finance MCP saves the data in the server’s `.finance-mcp/resource/` directory. After restarting in the same workspace, use the same `consumer` name to pick up where you left off.

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="An AI agent calls Finance MCP via CLI, MCP, HTTP or the Python SDK. CLS news and Binance candles are available. Tushare is marked TODO. The Data Pitfalls Guide explains news revisions and UTC day boundaries.">

| Dataset | Local storage | Notes from the built-in skill (in Chinese) |
| --- | --- | --- |
| [CLS news](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) | One JSONL file per Shanghai calendar day | [How news revisions can affect a backtest](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) |
| [Binance spot candles](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) | One Parquet file per symbol and UTC day | [Why one Shanghai day spans two files](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) |

## 🚀 Quickstart

Use Python 3.11 or newer on Linux or macOS. Activate the same Python environment in both terminals.

**1. Install Finance MCP**

For a published release that supports these examples, run `python -m pip install -U "finance-mcp>=0.2.0"`. To run from source, use the following commands.

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install -e .
```

**2. Start the service in terminal A and leave it running**

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# Optional on loopback. Uncomment and replace the token to enable authentication.
# export FLOWLLM_TOKEN="<your-private-token>"

# Host and port are optional. For these defaults, run finance-mcp start.
finance-mcp start service.host=127.0.0.1 service.port=8080
```

All three data jobs are callable by default. Startup does not download data.

**The local service needs no token by default.** Once the server has `FLOWLLM_TOKEN` or role credentials, all remote calls require a token, including health checks. The CLI reads its environment. HTTP and MCP use `Authorization: Bearer <token>`. Non-loopback listeners require authentication.

To switch ports, run `finance-mcp daemon stop` in the launch directory, then start with `finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp`. Run `export FLOWLLM_URL=http://127.0.0.1:8090` in terminal B. The CLI, HTTP and MCP examples below all use this address.

**3. Check readiness and make a call in terminal B**

```sh
# Optional. Override the service root if the host or port changed.
# export FLOWLLM_URL="http://127.0.0.1:8080"
# Required only for authenticated services. Use a valid token for this server.
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp health_check
finance-mcp cls_news_read limit=5
```

Check that `answer.ready` is `true`. The second command reads up to five saved articles. A new workspace returns an empty list without contacting a data provider.

Successful response, abbreviated · [Response fields](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/)

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "cls_news_read" }
}
```

## 🔌 Four ways to call the app

Read up to five recent articles without advancing a cursor. An empty workspace returns `{"items": []}`. To see article text, run `finance-mcp cls_news_download` first.

CLI, HTTP and MCP use the service in terminal A.

### CLI

```sh
finance-mcp cls_news_read limit=5
```

### HTTP

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

### MCP

Call `cls_news_read` over Streamable HTTP. In an existing MCP client, pass `{"limit":5}` as the tool arguments.

```python
import asyncio
import os
from fastmcp import Client

async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        result = await client.call_tool("cls_news_read", {"limit": 5})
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
        result = await app.call("cls_news_read", limit=5)
        print(result.answer)

asyncio.run(main())
```

[API details and more examples](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Startup options and authentication](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/)

## 📥 Download news and minute candles

Once the server can reach the providers, run these commands in terminal B.

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

Read the news in `answer.items`. The candle job returns a row count and paths to changed files. Prices live on the **server** under `.finance-mcp/resource/binance_klines/BTCUSDT/`.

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

For a one-off local run, use `finance-mcp start job=cls_news_read limit=5`. The `start job=…` form runs in the current process and exits without contacting the service.

## 📚 Documentation

| Goal | Guide |
| --- | --- |
| Start the service | [Quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [CLI, MCP, HTTP and Python examples](https://flowllm-ai.github.io/finance-mcp/#examples) |
| Connect a client | [Four interfaces](https://flowllm-ai.github.io/finance-mcp/docs/en/api/) · [Generate a skill and connect an agent](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) |
| Work with saved data | [CLS news and cursors](https://flowllm-ai.github.io/finance-mcp/docs/en/news/) · [Binance candles and UTC days](https://flowllm-ai.github.io/finance-mcp/docs/en/klines/) |
| Configure access and schedules | [Job parameters and results](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Scheduling and access](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) |
| Add a data source | [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Custom connectors](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) |

## 🤝 Contributing

[Open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) or [contribute a dataset, field note or code change](https://flowllm-ai.github.io/finance-mcp/contributing/). A reproducible observation about a single field is welcome on its own.

## 📄 License

Finance MCP is licensed under the [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
