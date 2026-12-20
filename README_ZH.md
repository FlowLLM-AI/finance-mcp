<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/logo.svg" alt="Finance MCP" width="460"></a>
</h1>

<p align="center">
  <strong>面向 AI Agent 的一站式金融数据服务，集成数据接口、下载管理与数据避坑 Skill。</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-267ac5?logo=python&amp;logoColor=white&amp;style=flat-square" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-297ca7?style=flat-square" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/flowllm/"><img src="https://img.shields.io/badge/Built_with-FlowLLM-4463cf?style=flat-square" alt="FlowLLM"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/"><img src="https://img.shields.io/badge/Agent_Skill-694ec7?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/"><img src="https://img.shields.io/badge/中文文档-008276?style=flat-square" alt="文档"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/简体中文-e88b21?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## 从股票行情到央行公告，一站找数据

[浏览 301 项数据与接口](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)。Tushare 覆盖股票、ETF、指数、财报、宏观等领域。287 个接口名中，55 项有专用采集规则，232 项按参数请求，实际权限取决于账号。另有 5 个行情数据集、7 个新闻源和 2 份发布日历。

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="Tushare 证券与宏观数据、加密货币、商品、新闻和日历汇入本地数据仓。">

| 数据 | 本地存储 | 内置 Skill 的避坑经验 |
| --- | --- | --- |
| [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)和[发布日历](https://flowllm-ai.github.io/finance-mcp/docs/zh/calendars/) | 按收到日期保存 JSONL | [快讯修订与历史截止时间](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/news.md) |
| [BTC](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/)、[原油与金银](https://flowllm-ai.github.io/finance-mcp/docs/zh/commodities/) | 按年或 UTC 日保存 Parquet | [跨日读取与缺失分钟](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/market.md) |
| [Tushare](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) | 逐市场独立分区 | [权限与覆盖检查](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/tushare.md) |

## 下载之后，知道数据齐不齐

- **持续更新。** [19 个定时任务](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)与手动下载复用同一套采集逻辑。Tushare 按各市场交易日和时段执行。
- **中断补缺。** [检查覆盖情况](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/)，找出 BTC 缺失时段。Tushare 历史分钟线重试可以复用已完成的小批次。
- **复查版本。** 在[工作区](https://flowllm-ai.github.io/finance-mcp/docs/zh/workspace/)保留分区记录。回测新闻时指定 `as_of`，只读取截止时刻已经收到的版本。

## 把踩过的坑交给 Agent

[内置 Skill](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/) 解释快讯为何会被修订、哪天要跨两个 UTC 文件、为什么分钟线行数正确仍可能缺数据。[按权限生成的指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) 列出当前身份能调用的命令。两份资料可以一起交给 Agent。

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

**3. 在终端 B 查询来源**

```sh
finance-mcp news_catalog
```

查看 `answer.cls.history`。即使首批快讯还未写入，也能看到可访问的来源。然后读取本地快讯。

```sh
finance-mcp news_read source=cls limit=5
```

最多读取 5 条已保存的快讯。首批数据写入前，`answer.items` 为 `[]`。[更多安装、启动和查询示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/)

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

## 在客户端读取已保存的快讯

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
| 管理远程服务器 | [免密 SSH 部署与维护](https://flowllm-ai.github.io/finance-mcp/docs/zh/maintenance/) |
| 增加数据源 | [应用架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [Tushare 组件](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) |

## 🤝 参与贡献

欢迎[提交 Issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)，或[贡献数据、使用经验和代码](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)。只写一条亲自验证过的字段使用经验也很有帮助。

## 📄 许可证

Finance MCP 采用 [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE) 许可证。
