<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.png" width="100" alt="Finance MCP"></a><br>
  Finance MCP
</h1>

<p align="center"><strong>Versioned financial data and usage notes for AI agents.</strong></p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="Monthly downloads"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github" alt="Monthly commits"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/development/#clone-badge"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/clones.svg" alt="GitHub clones in the last 14 days"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/en/"><img src="https://img.shields.io/badge/Docs-008276?style=flat-square" alt="Documentation"></a>
  <a href="https://deepwiki.com/FlowLLM-AI/finance-mcp"><img src="https://deepwiki.com/badge.svg" alt="DeepWiki"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## What is Finance MCP?

Finance MCP collects market data and news, keeps a copy of each revision and lets an agent read the exact version behind a result. Inspect the dataset notes before querying and check which dates the collection actually covered.

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/workflow.svg" width="100%" alt="Read source notes, list saved versions, then read a specific record through FlowLLM.">

| Connector | Dataset | Source |
| --- | --- | --- |
| `cls` | Cailian Press news | Tushare · `news` |
| `daily` | A-share daily prices | Tushare · `daily` |
| `gold` | Shanghai Gold Exchange daily prices | Tushare · `sge_daily` |
| `btc` | BTCUSDT hourly candles | Binance · `klines` |

Use [collection jobs](https://flowllm-ai.github.io/finance-mcp/docs/en/collection/) to save data. [DashScope search](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) answers a web query directly and does not add records to these datasets.

## Quickstart

Run the local catalog on Linux or macOS with Python 3.11+.

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git &&
cd finance-mcp &&
pip install -c constraints.txt -e .
```

```sh
finance-mcp start job=data_notes
```

```json
{
  "success": true,
  "answer": [
    { "connector": "cls", "provider": "tushare", "dataset": "news", "has_notes": true },
    { "connector": "daily", "provider": "tushare", "dataset": "daily", "has_notes": true },
    { "connector": "gold", "provider": "tushare", "dataset": "sge_daily", "has_notes": true },
    { "connector": "btc", "provider": "binance", "dataset": "klines", "has_notes": false }
  ],
  "metadata": { "job": "data_notes" }
}
```

`has_notes` indicates that a usage note is available. To check saved data, use [`data_list`](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/).

## One query, four interfaces

Start the service for CLI, MCP and HTTP. The Python SDK runs in your process.

```sh
finance-mcp start
```

| Interface | [`data_notes`](https://flowllm-ai.github.io/finance-mcp/#examples) |
| --- | --- |
| CLI | `finance-mcp data_notes` |
| MCP | `http://127.0.0.1:8080/mcp` · `data_notes` · `{}` |
| HTTP | `curl --json '{}' http://127.0.0.1:8080/data_notes` |
| Python SDK | `await app.call("data_notes")` |

## Connect an agent

```sh
finance-mcp start job=build_skill --output skills/finance-mcp/SKILL.md
```

[Generate a guide](https://flowllm-ai.github.io/finance-mcp/docs/en/agents/) at `skills/finance-mcp/SKILL.md` from the active configuration. An agent can follow `data_notes` → `data_list` → `data_read` to inspect and retrieve saved records.

## Documentation

[Quickstart](https://flowllm-ai.github.io/finance-mcp/docs/en/quickstart/) · [Collect and backfill](https://flowllm-ai.github.io/finance-mcp/docs/en/collection/) · [Tool reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Configuration](https://flowllm-ai.github.io/finance-mcp/docs/en/configuration/) · [Architecture](https://flowllm-ai.github.io/finance-mcp/docs/en/architecture/) · [Data contracts](https://flowllm-ai.github.io/finance-mcp/docs/en/data/) · [Development](https://flowllm-ai.github.io/finance-mcp/docs/en/development/)

[Contribute a dataset or a Markdown note](https://flowllm-ai.github.io/finance-mcp/contributing/). Finance MCP uses [FlowLLM](https://flowllm-ai.github.io/flowllm/) and is licensed under [Apache 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE).
