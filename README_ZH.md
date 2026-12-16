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
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/contributing/#克隆量徽章"><img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/clones.svg" alt="近 14 天克隆量"></a>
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

按需或定时采集**财联社快讯**和 **Binance 现货分钟线**。Finance MCP 把数据写入服务端的 `.finance-mcp/resource/` 目录。在同一工作区重启服务后，数据仍在。用相同的 `consumer` 名称读取快讯，就能从上次的位置接着读。

<img src="https://raw.githubusercontent.com/FlowLLM-AI/finance-mcp/main/docs/figure/finance-mcp-animated.svg" width="100%" alt="AI Agent 通过 CLI、MCP、HTTP 或 Python SDK 调用 Finance MCP。已支持财联社快讯和 Binance 分钟线，Tushare 待接入。数据踩坑指南提醒 Agent 留意快讯修订和 UTC 日期边界。">

| 数据 | 本地存储 | 内置 Skill 中的使用经验 |
| --- | --- | --- |
| [财联社快讯](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) | 按北京时间，每天一个 JSONL 文件 | [快讯修订为什么会影响回测](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) |
| [Binance 现货分钟线](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | 按交易对和 UTC 日期，每天一个 Parquet 文件 | [为什么查北京时间的一整天要读两个文件](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) |

## 🚀 快速开始

在 Linux 或 macOS 上使用 Python 3.11 及以上版本。两个终端使用同一个 Python 环境。

**1. 安装 Finance MCP**

以下示例需要 0.2.0 或更高版本。可用 `python -m pip install -U "finance-mcp>=0.2.0"` 安装 PyPI 上的正式版，也可以直接从源码安装。

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install -e .
```

**2. 终端 A 启动服务，保持运行**

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# 可选：本机默认免鉴权。启用鉴权时取消下一行注释并替换令牌
# export FLOWLLM_TOKEN="<your-private-token>"

# 地址和端口均可选。使用默认值时可简写为 finance-mcp start
finance-mcp start service.host=127.0.0.1 service.port=8080
```

三个数据任务默认都能通过服务调用。启动时不会自动下载数据。

**只在本机使用时，默认无需 token。** 服务端设置 `FLOWLLM_TOKEN` 或配置角色令牌后，每次远程调用都必须带有效 token，包括健康检查。CLI 自动读取环境变量，HTTP 和 MCP 使用 `Authorization: Bearer <token>`。监听非回环地址必须启用鉴权。

如需换端口，可先在启动目录执行 `finance-mcp daemon stop`，再用 `finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp` 启动服务。在终端 B 执行 `export FLOWLLM_URL=http://127.0.0.1:8090`。下面的 CLI、HTTP 和 MCP 示例都会使用这个地址。

**3. 终端 B 检查服务并调用**

```sh
# 可选：改了地址或端口时，填服务根地址
# export FLOWLLM_URL="http://127.0.0.1:8080"
# 仅在服务启用鉴权时必填，使用服务端认可的令牌
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp health_check
finance-mcp cls_news_read limit=5
```

确认 `answer.ready` 为 `true`。第二条读取最近 5 条已保存的快讯。新工作区返回空列表，整个检查无需访问数据源。

成功响应节选 · [返回字段](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/)

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "cls_news_read" }
}
```

## 🔌 四种接入方式

用下面任意一种方式读取最近 5 条快讯。新工作区会返回 `{"items": []}`。想看到正文，先运行 `finance-mcp cls_news_download`。省略 `consumer` 可以保留阅读进度。

CLI、HTTP 和 MCP 使用终端 A 的服务。

### CLI

```sh
finance-mcp cls_news_read limit=5
```

### HTTP

开启鉴权时，给 `curl` 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。

```sh
curl --json '{"limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

### MCP

通过 Streamable HTTP 调用 `cls_news_read`。已有 MCP 客户端时，直接传入 `{"limit":5}` 即可。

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

在 Python 进程内直接调用，无需启动服务或配置 token。在服务启动目录运行，读取同一份 `.finance-mcp/` 数据。

```python
import asyncio
from finance_mcp import FinanceMcpApp

async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("cls_news_read", limit=5)
        print(result.answer)

asyncio.run(main())
```

[接口参数与更多示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [启动参数与鉴权示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)

## 📥 下载快讯和分钟线

服务能访问数据源后，在终端 B 执行。

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

快讯正文在 `answer.items` 中。K 线下载返回行数和本次改写的文件路径，价格保存在**服务端**的 `.finance-mcp/resource/binance_klines/BTCUSDT/` 下。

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

只想在本地执行一次时，运行 `finance-mcp start job=cls_news_read limit=5`。`start job=…` 会在当前进程执行后退出，不连接已运行的服务。

## 📚 文档

| 想做什么 | 阅读入口 |
| --- | --- |
| 启动服务 | [快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [CLI、MCP、HTTP 和 Python 示例](https://flowllm-ai.github.io/finance-mcp/zh/#examples) |
| 接入服务 | [四种接入方式](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [生成 Skill 和接入 Agent](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) |
| 使用已下载的数据 | [财联社快讯与阅读进度](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) · [Binance 分钟线与跨日读取](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) |
| 配置与调度 | [任务参数与返回值](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [定时更新与访问权限](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/) |
| 增加数据源 | [应用架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [自定义连接器](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) |

## 🤝 参与贡献

欢迎[提交 Issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)，或[贡献数据、使用经验和代码](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)。只写一条亲自验证过的字段使用经验也很有帮助。

## 📄 许可证

Finance MCP 采用 [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE) 许可证。
