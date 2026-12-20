<h1 align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/"><img src="docs/figure/logo.svg" alt="Finance MCP" width="394"></a>
</h1>

<p align="center">
  <strong>面向 AI Agent 的一站式金融数据服务，集成数据接口、下载管理与Agent 调用指南。</strong>
</p>

<p align="center">
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/Python-3.11%2B-2577bd?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.11+"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/v/finance-mcp?style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="PyPI version"></a>
  <a href="https://pypi.org/project/finance-mcp/"><img src="https://img.shields.io/pypi/dm/finance-mcp?label=&amp;style=flat-square&amp;logo=pypi&amp;logoColor=white" alt="Monthly downloads"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/FlowLLM-AI/finance-mcp?style=flat-square&amp;logo=github&amp;logoColor=white" alt="GitHub monthly commits"></a>
  <a href="https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE"><img src="https://img.shields.io/badge/-Apache--2.0-2577bd?style=flat-square&amp;logo=apache&amp;logoColor=white" alt="Apache 2.0"></a>
  <br>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/"><img src="https://img.shields.io/badge/-%E6%95%B0%E6%8D%AE%E7%9B%AE%E5%BD%95-077ba2?style=flat-square&amp;logo=databricks&amp;logoColor=white" alt="数据目录"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/"><img src="https://img.shields.io/badge/-%E4%B8%8B%E8%BD%BD%E7%AE%A1%E7%90%86-00877d?style=flat-square&amp;logo=icloud&amp;logoColor=white" alt="下载管理"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/"><img src="https://img.shields.io/badge/-Agent_Skill-6753d5?style=flat-square&amp;logo=github&amp;logoColor=white" alt="Agent Skill"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/"><img src="https://img.shields.io/badge/-%E5%BF%AB%E9%80%9F%E5%BC%80%E5%A7%8B-204574?style=flat-square&amp;logo=readthedocs&amp;logoColor=white" alt="快速开始"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/readme/"><img src="https://img.shields.io/badge/-English-2577bd?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="English"></a>
  <a href="https://flowllm-ai.github.io/finance-mcp/zh/readme/"><img src="https://img.shields.io/badge/-%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-df8014?style=flat-square&amp;logo=googletranslate&amp;logoColor=white" alt="简体中文"></a>
</p>

## 301 项金融数据与接口

查一只股票的日线、核实央行公告的发布时间，或复盘比特币昨天的收盘价。Finance MCP 把数据存到本地，管理后续更新，并提供[数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)。

<img src="docs/figure/readme-catalog.svg" width="100%" alt="287 个 Tushare 接口、5 个行情数据集、7 个新闻源和 2 份日历。">

| 想查什么 | 在[数据目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)里搜 | 下载前先确认 |
| --- | --- | --- |
| [股票、ETF 和指数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) | `daily` · `fund_daily` · `index_weight` · `hk_daily` · `us_daily` | 先查对应市场的交易日历和当日证券名单。 |
| [宏观、利率和公告](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/catalog/) | `cn_cpi` · `cn_gdp` · `shibor` · `anns_d` | 分清接口按交易日、公告日还是报告期查询。 |
| [比特币](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | `binance_1min` · `binance_daily` | 分钟线按 UTC 日存储，官方日线按北京时间单独下载。 |
| [原油、黄金和白银](https://flowllm-ai.github.io/finance-mcp/docs/zh/commodities/) | `wti_daily` · `metals_daily` · `metals_spot` | WTI 看实际报价日。金银快照免密钥，日线需要 `GOLD_API_KEY`。 |
| [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)与[发布日历](https://flowllm-ai.github.io/finance-mcp/docs/zh/calendars/) | `cls` · `fed` · `nbs_calendar` · `fomc_calendar` | 预告日期不能当作实际发布时间。7 个新闻源里，只有财联社支持按日期补采。 |

**其中 287 项是 Tushare 接口名。** 55 项有专用采集规则，232 项按参数请求。[接口清单](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/catalog/)列出支持的参数，实际访问范围取决于账号权限。

## 管理下载，查缺补漏

[19 个定时任务](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)负责持续更新。6 个采集新闻、日历与行情，另外 13 个按 [Tushare 各市场时间表](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/schedule/)执行。一个工作区内，同一账号的手动下载和定时下载共用 Tushare 限速。

**例如，BTC 少了一根分钟线。** 完整 UTC 日应有 1,440 根已收盘分钟线。发现缺口后，重新下载当天的数据，按 `open_time` 合并，再检查每个时间点。

<img src="docs/figure/readme-repair.svg" width="100%" alt="UTC 12:03 缺一根，补采当天，再核对 1,440 个不同的分钟时间点。">

- **中断后接着下。** [Tushare 历史分钟线](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/stocks/)能复用已完成的小批次。先看 `metadata.failures` 定位失败项，再重试。
- **查清用的是哪一版。** 新闻按 JSONL 保存，行情按 Parquet 分区。保留查询参数与[分区版本号](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/storage/)，在版本保留期内复查结果。
- **逐只股票核对。** 沪深分钟线要逐代码、逐交易日核对时间点。少一分钟又重复一分钟，总行数仍然正确。

## 用 Agent Skill 查询数据

将[中英文双语 SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) 放到 Agent 技能目录的 `finance-mcp/` 下。Agent 可以按 CLI 示例查目录、读取和补采数据，也可以用 MCP 调用同一任务。

**10:05 的回测能用更正后的快讯吗？** 原稿 10:03 收到，更正稿 10:09 才到。把 `as_of` 设为 10:05，当时能看到的只有原稿。

<img src="docs/figure/readme-skill.svg" width="100%" alt="10:05 只能使用 10:03 收到的原稿，更正稿 10:09 才到。">

| 避坑笔记 | Agent 用数据前要检查什么 |
| --- | --- |
| [快讯修订](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) | 核对每一版的收到时间。历史回看时省略 `consumer`，保留订阅进度。 |
| [BTC 收盘与跨日](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | 北京时间一天跨两个 UTC 文件。要算昨天涨跌，比较最近两根已收盘日线。 |
| [Tushare 覆盖与冲突](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) | 实时窗口看 `missing`，合并数据表前先看 `partition.status` 是否有冲突。 |

另可[按当前权限生成调用指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/)，告诉 Agent 能运行哪些命令。权限变化后重新生成。

## 快速开始

在 Linux 或 macOS 上打开两个终端，使用同一个 Python 3.11+ 环境，在仓库根目录操作。

**1. 从源码安装**

```sh
python -m pip install .
```

**2. 终端 A 启动服务，保持运行**

默认开启 19 个定时任务。启动后会联网采集并写入 `.finance-mcp/resource/`。配置 `TUSHARE_TOKEN` 后会使用对应账号的额度。缺少上游密钥时跳过依赖它的采集。启动前可先[配置权限和调度](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)。

```sh
finance-mcp start
```

**3. 终端 B 查目录，再读数据**

```sh
finance-mcp news_catalog
```

先看 `answer.cls.history`。即使首批新闻还没写入，也能查到来源。行情用 `finance-mcp market_catalog`，Tushare 用 `finance-mcp tushare_catalog`。

```sh
finance-mcp news_read source=cls limit=5
```

最多返回 5 条已保存的快讯。首批数据到达前，`answer.items` 可能为空。[完整快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/)

## 动手试一试

<details>
<summary>下载并核对 Tushare A 股日线</summary>

在服务端设置 `TUSHARE_TOKEN`。把下面三处 `20261218` 换成同一个已收盘的交易日。下载会使用账号额度。

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

`complete` 表示文件通过摘要校验且无已标记的记录冲突。还要核对交易日、行数和证券名单。 [Tushare 指南](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/)

</details>

<details>
<summary>检查一天的 BTC 分钟线，补采后复查</summary>

换成要检查的完整 UTC 日，范围包含起日，排除结束日。

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

若 `answer.complete` 为假，先在 `answer.days` 查看缺口。在服务启动目录执行下面的本地命令向币安补采，再运行上面的检查命令。

```sh
finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

查看最近 7 天的北京时间日线，直接读取单独下载的 `binance_daily`。

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

[下载管理](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/) · [工作区目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/workspace/)

</details>

<details>
<summary>查 10:05 已收到的财联社快讯，保留订阅进度</summary>

换成工作区保存过修订历史的日期。事后补采的正文无法证明当时已经能看到哪一版。

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

</details>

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
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/news_read"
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

如果服务是你启动的，在原启动目录查看状态或停止服务。自定义工作区时带上相同的 `workspace_dir=…`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## 文档与贡献

[文档首页](https://flowllm-ai.github.io/finance-mcp/docs/zh/) · [任务参考](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [SSH 部署与维护](https://flowllm-ai.github.io/finance-mcp/docs/zh/maintenance/) · [应用架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [Tushare 组件](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/)

遇到异常字段或数据延迟？欢迎[贡献一条使用经验](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)，写下数据集、日期、预期结果和实际观察。也欢迎贡献新数据源和代码。

[提交问题](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) · [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE)
