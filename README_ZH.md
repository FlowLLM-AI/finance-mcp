<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/"><img src="docs/figure/logo.svg" alt="Finance MCP" width="599"></a>
</h1>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/python-3.11%2B-blue?logo=python&amp;logoColor=white" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/badge/PyPI-finance--mcp-3775A9?logo=pypi&amp;logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp" alt="月下载量"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github" alt="提交记录"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-black" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/"><img src="https://img.shields.io/badge/-Catalog-1674bd?logo=databricks&amp;logoColor=white" alt="数据目录"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/"><img src="https://img.shields.io/badge/-Downloads-00877d?logo=icloud&amp;logoColor=white" alt="下载管理"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/"><img src="https://img.shields.io/badge/-Agent_Skill-6753d5?logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/-Quickstart-204574?logo=readthedocs&amp;logoColor=white" alt="快速开始"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/English-Click-yellow" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/Chinese-Click-orange" alt="简体中文"></a>
</p>

<p align="center">
  <strong>面向 AI Agent 的统一金融数据基础设施。</strong>
</p>

## Finance MCP 是什么？

Finance MCP 是一个开源金融数据服务。它定时采集财经快讯、发布日历和市场行情，保存在本地。你和 Agent 可以通过 CLI、HTTP、MCP 或 Python SDK 查询同一份数据。

例如，复盘上午 10:05 的市场时，先查当时收到的快讯，再核对相关股票的分钟线。Finance MCP 会保留快讯的修订记录，也能告诉你哪些证券缺了哪一分钟。

<img src="docs/figure/readme-catalog.svg" width="100%" alt="286 个 Tushare 接口、5 个行情数据集、7 个新闻源和 2 份日历。">

## 为什么用 Finance MCP？

- **找到合适的数据。** 在[数据目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)中按标的、机构或接口名搜索 300 项数据与接口，查看更新频率、时间口径和访问条件。
- **知道哪里缺数据。** [检查下载结果](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/)，找出漏掉的 BTC 分钟线。Tushare 历史分钟下载中断后，可以复用已校验的小批次。
- **把真实的数据问题变成自动检查。** 有些 15 分钟线一根没少，成交量却放大了约 100 倍。Finance MCP 用日线复核这些历史记录，在[避坑手册](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/)里记录样本、验证方法和适用范围。
- **让 Agent 用对数据。** 内置 [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) 说明如何查询和校验。[数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)用具体案例解释快讯修订、跨日行情和回测时点。

## 📰 最新动态

**Tushare**　[历史分钟线](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/stocks/)保留交易当天的代码。[实时分钟](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/realtime/)可合并补采记录，或只列出截至指定分钟已成交的证券。[集合竞价](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/storage/)可按股票和 ETF 名单重新分类。

## 🚀 快速开始

### 安装

Finance MCP 基于 FlowLLM 0.4.6，支持 Linux 和 macOS，需要 Python 3.11 及以上版本。安装已发布的稳定版可用 `python -m pip install finance-mcp`。要试用当前源码，请在仓库根目录执行以下命令。

```sh
python -m pip install .
```

### 终端 A · 启动服务并保持运行

默认开启 19 个定时任务。启动后会联网采集并写入 `.finance-mcp/resource/`。配置 `TUSHARE_TOKEN` 后会使用对应账号的额度。缺少上游密钥时跳过依赖它的采集。启动前可先[配置权限和调度](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)。

```sh
finance-mcp start
```

### 终端 B · 查目录，再读 5 条快讯

激活同一个 Python 环境。CLI 默认连接 `http://127.0.0.1:8080`。查目录无需等首批新闻下载完成。

```sh
finance-mcp news_catalog
```

**返回节选**　`answer.cls` 显示财联社每 5 分钟刷新一次，支持历史补采。

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news" }
  }
}
```

```sh
finance-mcp news_read source=cls limit=5
```

在 `answer.items` 中查看最多 5 条本地快讯。首次采集完成前，结果可能是空列表。省略 `consumer` 会保留订阅进度。

[完整快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [端口与鉴权](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)

## 🤝 将 Finance MCP 接入你的 Agent

将[中文版 SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)保存到 Agent 技能目录下的 `finance-mcp/SKILL.md`，再重新加载技能。[英文版](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) 使用相同的技能名，两种语言任选一份安装。

保持服务运行，在 Agent 的终端执行 `finance-mcp health_check`。确认 `answer.ready` 为 `true` 后，在新会话中试试这句话。

> 用 Finance MCP 查看本地最近 5 条财联社快讯，列出发布时间和原文链接。保留我的阅读进度。如果还没有数据，请告诉我。

使用 MCP 时，连接 `http://127.0.0.1:8080/mcp`，调用 `news_read`，参数为 `{"source":"cls","limit":5}`。

<details>
<summary>为当前身份生成调用指南</summary>

在终端 B 用 `language=zh` 或 `language=en` 选择语言。省略时沿用服务的 `skill.language` 设置，默认英文。请将生成的同名指南另存，避免覆盖内置 Skill。

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

</details>

<details>
<summary>通过 CLI、HTTP、MCP 或 Python SDK 读取 5 条快讯</summary>

CLI、HTTP 和 MCP 连接已启动的服务。SDK 直接读取本地工作区。四个示例都保留阅读进度。

**CLI**

```sh
finance-mcp news_read source=cls limit=5
```

**HTTP**

开启鉴权时，给 `curl` 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

**MCP**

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

**Python SDK**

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

[对照四种调用示例](https://flowllm-ai.github.io/finance-mcp/zh/#examples) · [接口参考](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/)

</details>

## 🔎 Finance MCP 如何工作？

### 1. 按问题选择数据源

| 想查什么 | 在[数据目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)里搜 | 下载前先确认 |
| --- | --- | --- |
| [股票、ETF 和指数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) | `daily` · `fund_daily` · `index_weight` · `hk_daily` · `us_daily` | 先查对应市场的交易日历和当日证券名单。 |
| [宏观、利率和公告](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/catalog/) | `cn_cpi` · `cn_gdp` · `shibor` · `anns_d` | 分清接口按交易日、公告日还是报告期查询。 |
| [比特币](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | `binance_1min` · `binance_daily` | 分钟线按 UTC 日存储，官方日线按北京时间单独下载。 |
| [原油、黄金和白银](https://flowllm-ai.github.io/finance-mcp/docs/zh/commodities/) | `wti_daily` · `metals_daily` · `metals_spot` | WTI 看实际报价日。金银快照免密钥，日线需要 `GOLD_API_KEY`。 |
| [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)与[发布日历](https://flowllm-ai.github.io/finance-mcp/docs/zh/calendars/) | `cls` · `fed` · `nbs_calendar` · `fomc_calendar` | 预告日期不能当作实际发布时间。7 个新闻源里，只有财联社支持按日期补采。 |

**其中 286 项是 Tushare 接口名。** 55 项有专用采集规则，231 项按参数请求。[接口清单](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/catalog/)列出支持的参数，实际访问范围取决于账号权限。

### 2. 定时采集，检查缺口

[19 个定时任务](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)负责持续更新。6 个采集新闻、日历与行情，另外 13 个按 [Tushare 各市场时间表](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/schedule/)执行。一个工作区内，同一账号的手动下载和定时下载共用 Tushare 限速。

**例如，BTC 少了一根分钟线。** 完整 UTC 日应有 1,440 根已收盘分钟线。发现缺口后，重新下载当天的数据，按 `open_time` 合并，再检查每个时间点。

<img src="docs/figure/readme-repair.svg" width="100%" alt="UTC 12:03 缺一根，补采当天，再核对 1,440 个不同的分钟时间点。">

<details>
<summary>检查一天的 BTC 分钟线，补采后复查</summary>

换成要检查的完整 UTC 日，范围包含起日，排除结束日。

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

若 `answer.complete` 为假，先在 `answer.days` 查看缺口。在服务启动目录执行下面的本地命令向币安补采，再运行上面的检查命令。

```sh
finance-mcp run market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

查看最近 7 天的北京时间日线，直接读取单独下载的 `binance_daily`。

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

[下载管理](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/) · [工作区目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/workspace/)

</details>

### 3. 按当时可见的信息复盘

**10:05 的回测能用更正后的快讯吗？** 原稿 10:03 收到，更正稿 10:09 才到。把 `as_of` 设为 10:05，当时能看到的只有原稿。

<img src="docs/figure/readme-skill.svg" width="100%" alt="10:05 只能使用 10:03 收到的原稿，更正稿 10:09 才到。">

<details>
<summary>查 10:05 已收到的财联社快讯，保留订阅进度</summary>

换成工作区保存过修订历史的日期。事后补采的正文无法证明当时已经能看到哪一版。

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

</details>

### 4. 核对证券代码和交易日

一只股票漏了一分钟，又重复了一分钟，总行数仍然正确。核对沪深股票时，逐代码、逐交易日检查每个时间点。遇到改码，先看 `raw_missing` 和 `aliases`，分别记录被替换的原始代码和对应的历史代码。

<details>
<summary>下载并核对 Tushare A 股日线</summary>

在启动服务前设置上游密钥 `TUSHARE_TOKEN`，并按[鉴权指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)在两个终端设置相同的 `FLOWLLM_TOKEN`。已启动的服务需重启。把三处 `20261218` 换成同一个已收盘交易日。下载会消耗上游额度。

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

`complete` 表示文件通过摘要校验且无已标记的记录冲突。还要核对交易日、行数和证券名单。 [Tushare 指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/)

</details>

### 查看状态与停止

如果服务是你启动的，在原启动目录查看状态或停止服务。自定义工作区时带上相同的 `workspace.root=…`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## 🤝 社区与贡献

遇到异常字段或数据延迟？欢迎[贡献一条使用经验](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)，写下数据集、日期、预期结果和实际观察。也欢迎贡献新数据源和代码。

[提交问题](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)

## 📚 文档

| 标签 | 文档 |
| --- | --- |
| 快速开始 | [文档导览](https://flowllm-ai.github.io/finance-mcp/docs/zh/) · [安装与启动](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) |
| 数据指南 | [数据目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/) · [数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/) · [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) · [BTC](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) |
| Tushare | [首次查询](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) · [时间线](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/schedule/) · [实时分钟](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/realtime/) · [版本与冲突](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/storage/) |
| 下载管理 | [补采](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/) · [服务配置](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/) · [工作区](https://flowllm-ai.github.io/finance-mcp/docs/zh/workspace/) · [SSH 部署](https://flowllm-ai.github.io/finance-mcp/docs/zh/maintenance/) |
| 接口参考 | [调用方式](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [任务与参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) |
| 开发者 | [应用架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [Tushare 组件](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) · [参与贡献](https://flowllm-ai.github.io/finance-mcp/zh/contributing/) |

## ⚖️ 许可证

Finance MCP 采用 [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE) 开源。
