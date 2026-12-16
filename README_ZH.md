<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.png" width="100" alt="Finance MCP"></a><br>
  Finance MCP
</h1>

<p align="center"><strong>为 AI Agent 提供可追溯的金融数据和使用经验。</strong></p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="月下载量"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github" alt="月提交量"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/development/#克隆量徽章"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/clones.svg" alt="近 14 天克隆量"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/"><img src="https://img.shields.io/badge/中文文档-008276?style=flat-square" alt="文档"></a>
  <a href="https://deepwiki.com/FlowLLM-AI/finance-mcp"><img src="https://deepwiki.com/badge.svg" alt="DeepWiki"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## 什么是 Finance MCP？

Finance MCP 采集行情和新闻，保留每次修订。Agent 可以先读数据源的使用经验，再核对覆盖日期，并通过版本键重新读取分析时用的那份数据。

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/workflow.svg" width="100%" alt="通过 FlowLLM 阅读来源经验、列出已保存版本，再用完整版本键读取记录。">

| 连接器 | 数据 | 来源 |
| --- | --- | --- |
| `cls` | 财联社快讯 | Tushare · `news` |
| `daily` | A 股日行情 | Tushare · `daily` |
| `gold` | 上海黄金交易所日行情 | Tushare · `sge_daily` |
| `btc` | BTCUSDT 小时 K 线 | Binance · `klines` |

用[采集任务](https://flowllm-ai.github.io/finance-mcp/docs/zh/collection/)保存数据。[DashScope 搜索](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/)直接返回网页搜索结果，不写入上述数据集。

## 快速开始

在 Linux 或 macOS 上使用 Python 3.11 及以上版本查看本地数据目录。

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

`has_notes` 表示有可读的使用经验。查看本地已保存的数据请用 [`data_list`](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/)。

## 四种方式查询同一份数据

CLI、MCP 和 HTTP 共用以下服务。Python SDK 直接在当前进程运行。

```sh
finance-mcp start
```

| 入口 | [`data_notes`](https://flowllm-ai.github.io/finance-mcp/zh/#examples) |
| --- | --- |
| CLI | `finance-mcp data_notes` |
| MCP | `http://127.0.0.1:8080/mcp` · `data_notes` · `{}` |
| HTTP | `curl --json '{}' http://127.0.0.1:8080/data_notes` |
| Python SDK | `await app.call("data_notes")` |

## 接入 Agent

```sh
finance-mcp start job=build_skill language=zh --output skills/finance-mcp/SKILL.md
```

根据当前配置[生成指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/)，写入 `skills/finance-mcp/SKILL.md`。Agent 可按 `data_notes` → `data_list` → `data_read` 的顺序查找并读取数据。

## 文档

[快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [采集与回补](https://flowllm-ai.github.io/finance-mcp/docs/zh/collection/) · [工具参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [配置](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/) · [架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [数据协议](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) · [开发与验证](https://flowllm-ai.github.io/finance-mcp/docs/zh/development/)

欢迎[贡献数据集或 Markdown 使用经验](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)。Finance MCP 基于 [FlowLLM](https://flowllm-ai.github.io/flowllm/zh/) 构建，采用 [Apache 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE) 许可。
