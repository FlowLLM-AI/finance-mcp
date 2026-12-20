<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="460"></a>
</h1>

<p align="center">
  <strong>面向 AI Agent 的金融数据 MCP 服务，支持采集与本地持久化。</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="月下载量"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github&amp;logoColor=white" alt="月提交量"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/"><img src="https://img.shields.io/badge/中文文档-008276?style=flat-square" alt="文档"></a>
  <a href="https://deepwiki.com/FlowLLM-AI/finance-mcp"><img src="https://img.shields.io/badge/DeepWiki-Ask_Devin-152E57?style=flat-square&amp;logo=readme&amp;logoColor=white" alt="在 DeepWiki 上了解 Finance MCP"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## 📊 Finance MCP 是什么？

按需或定时采集**新闻和发布日历**、**币安分钟线和日线**、**WTI 油价**。数据保存在服务端的 `.finance-mcp/resource/` 下。重启后用同一个 `consumer` 名称接着读。Tushare 有独立的任务和目录。

开发版提供 [Tushare 历史与实时数据](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/)，支持按权限定时采集、分区校验和本地查询。请从源码安装开发版。

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="AI Agent 通过 CLI、MCP、HTTP 或 Python SDK 调用 Finance MCP。已支持财联社快讯和 Binance 分钟线，Tushare 按权限启用。数据踩坑指南提醒 Agent 留意快讯修订和 UTC 日期边界。">

| 数据 | 本地存储 | 内置 Skill 中的使用经验 |
| --- | --- | --- |
| [新闻和日历](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) | 按北京时间，每天一个 JSONL 文件 | [快讯修订为什么会影响回测](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/news.md) |
| [行情与日线](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | 日线按年保存，分钟线按 UTC 日保存 | [为什么查北京时间的一整天要读两个文件](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/market.md) |

## 🚀 快速开始

在 Linux 或 macOS 上打开两个终端，使用同一个 Python 3.11+ 环境。

**1. 在仓库根目录安装当前版本**

```sh
python -m pip install .
```

**2. 在终端 A 启动服务，保持运行**

默认开启 19 个定时任务。启动会联网采集新闻、日历和行情。金银日线需要 `GOLD_API_KEY`。Tushare 按计划使用 `TUSHARE_TOKEN` 对应账号的额度。缺少密钥时跳过对应采集。

```sh
finance-mcp start
```

**3. 在终端 B 读取本地快讯**

```sh
finance-mcp news_read source=cls limit=5
```

最多读取 5 条已保存的快讯。首批数据写入前，`answer.items` 为 `[]`。[更多安装、启动和查询示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/)

## 🔌 四种接入方式

四个示例都读取最多 5 条已保存的快讯，保留阅读进度。CLI 和 HTTP 返回完整 JSON，快讯在 `answer.items` 中。MCP 和 Python SDK 示例直接打印 `answer`，尚无数据时显示 `{'items': []}`。

CLI、HTTP 和 MCP 使用终端 A 的服务。如需手动刷新，可运行 `finance-mcp start job=news_download 'sources=["cls"]'`。

### CLI

```sh
finance-mcp news_read source=cls limit=5
```

### HTTP

开启鉴权时，给 `curl` 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/news_read"
```

### MCP

通过 Streamable HTTP 调用 `news_read`。已有 MCP 客户端时，直接传入 `{"source":"cls","limit":5}` 即可。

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

在 Python 进程内直接调用，无需启动服务或配置 token。在服务启动目录运行，读取同一份 `.finance-mcp/` 数据。

```python
import asyncio
from finance_mcp import FinanceMcpApp

async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        print(result.answer)

asyncio.run(main())
```

[接口参数与更多示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [启动参数与鉴权示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)

## 📥 下载新闻和行情

在服务启动目录执行以下本地命令。远程触发下载时，在服务端和客户端配置 `FLOWLLM_TOKEN`。

```sh
finance-mcp start job=news_download 'sources=["cls"]'
finance-mcp news_read source=cls limit=5
finance-mcp start job=market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
```

快讯正文在 `answer.items`。每个行情下载结果包含行数和改写的文件，路径相对 `.finance-mcp/resource/market/`。用 `market_coverage` 检查缺失的分钟。

## 🤖 生成 Skill，接入 Agent

保持服务运行，在终端 B 执行以下命令。将 `.finance-mcp/generated-skills/finance-mcp/` 目录放入 Agent 的技能目录，并为它配置 CLI 或 MCP 访问权限。

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> 下载最新的财联社快讯，摘要最近 5 条，附上发布时间和原文链接。保留我的阅读进度。

生成的指南列出当前身份可用的命令和对应的 MCP 工具。需要了解数据修订、阅读进度和跨日读取时，参阅[内置 Skill 与使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/)。保留阅读进度时应省略 `consumer`。

## 🛑 查看状态与停止

在服务启动目录执行。自定义工作区时加上相同的 `workspace_dir=…`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

只想在本地执行一次时，运行 `finance-mcp start job=news_read source=cls limit=5`。`start job=…` 会在当前进程执行后退出，不连接已运行的服务。

## 📚 文档

| 想做什么 | 阅读入口 |
| --- | --- |
| 启动服务 | [快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [CLI、MCP、HTTP 和 Python 示例](https://flowllm-ai.github.io/finance-mcp/zh/#examples) |
| 接入服务 | [四种接入方式](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [生成 Skill 和接入 Agent](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) |
| 使用已下载的数据 | [财联社快讯与阅读进度](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) · [Binance 分钟线与跨日读取](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) |
| 配置与调度 | [任务参数与返回值](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [定时更新与访问权限](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/) |
| 增加数据源 | [应用架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [Tushare 组件](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) |

## 🤝 参与贡献

欢迎[提交 Issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)，或[贡献数据、使用经验和代码](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)。只写一条亲自验证过的字段使用经验也很有帮助。

## 📄 许可证

Finance MCP 采用 [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE) 许可证。
