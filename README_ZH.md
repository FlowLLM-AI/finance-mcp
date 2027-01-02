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

## 💡 Finance MCP 是什么？

**[Finance MCP](https://flowllm-ai.github.io/finance-mcp/zh/)** 是面向 AI Agent 和量化研究的开源金融数据服务。它[定时采集](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/)快讯、财经日历和行情，保存在本地。你和 Agent 可以通过命令行、MCP、HTTP 或 [Python](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) 查询同一份存档，回看快讯的历史版本，检查行情是否完整。

我们把采集和核验中遇到的问题写进 **[Tushare 数据避坑手册](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/)**，把能稳定复现、适用范围明确的检查写进代码。遇到历史换码、行情缺失或成交量异常时，可以在[数据目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)按接口名或案例编号查找样本和核对步骤。

<img src="docs/figure/readme-catalog.svg" width="100%" alt="300 项数据与接口。10:05 的快照选中财联社原稿。BTC 覆盖检查发现 UTC 12:03 缺了一根分钟线。">

## ✨ 为什么用 Finance MCP？

**17 根 15 分钟线一根不少，成交量却放大了约 100 倍。** 2024 年 6 月 14 日，`601328.SH` 的旧档就有这个问题。直接除以 100，全天合计仍比日线多 9 股。

[案例 T21](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/#t21-上海部分-15-分钟线的成交量放大约-100-倍) 记录了用 1 分钟线、5 分钟线和日线交叉核对的过程。现在，`tushare_coverage` 会在已核实的证券和日期范围内比较 15 分钟成交量合计与日线成交量，列出不一致的证券。

| 回测前要确认什么 | 用 Finance MCP 怎么查 |
| --- | --- |
| 10:05 能看到哪一版快讯？ | [按接收时间回放](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/)。10:03 收到原稿、10:09 收到更正，查询 10:05 的快照只会看到原稿。 |
| 上次读完后，哪些快讯有了更正？ | 用 `news_read_changes` 从上次的游标继续读，按接收顺序[追踪原稿和后续修订](https://flowllm-ai.github.io/finance-mcp/docs/zh/lifecycle/)。 |
| 一天的分钟线齐了吗？ | 用 `market_coverage` 逐个核对 BTC 分钟时间戳。一个 UTC 日即便有 1,440 行，一条重复记录也可能掩盖一个缺口。 |
| 用今天的代码能找到过去的成交吗？ | [案例 T01](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/#t01-日线用新代码分钟线仍用旧代码) 中，同一天的日线用 `601360.SH`，分钟线用 `601313.SH`。按交易日核对代码，避免漏掉整天的成交。 |

## 📰 最新动态

- **2026 年 12 月** · 源码中的 [finance 插件](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/plugins/finance/plugin.yaml)统一组织新闻、行情和 Tushare，一份配置就能启用三类数据。

## 🚀 快速开始

在 Linux 或 macOS 上准备 Python 3.11+，打开两个使用同一 Python 环境的终端。想先离线试用，安装完成后可以直接[回放一条模拟快讯](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/)。

### 1. 安装 Finance MCP

在**终端一**任选一种方式安装。

**从 PyPI 安装**

```sh
pip install finance-mcp
```

**从源码安装**

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install .
```

用 [Docker Compose](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/#docker) 在本机查询目录和存档，默认关闭自动采集。

### 2. 启动 Finance MCP

**只读本地数据**时，直接运行 `finance-mcp run news_catalog` 或 `finance-mcp run news_read source=cls limit=5`，无需启动服务。

**需要自动采集**时，先[检查凭据和时间表](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)。服务默认启用 19 个定时任务，会访问上游并写入 `.finance-mcp/resource/`。Tushare 下载会消耗所配置的 `TUSHARE_TOKEN` 对应的账号额度。缺少必要凭据时，会跳过对应的采集。

在**终端一**启动服务，保持运行。

```sh
finance-mcp start
```

### 3. 验证服务

在**终端二**进入相同目录，运行 `finance-mcp health_check`。确认 `ready` 为 `true` 后，查看数据源目录。默认服务地址是 `http://127.0.0.1:8080`。

```sh
finance-mcp news_catalog --json
```

找到 `answer.cls`。新工作区第一次轮询完成前，可能看到以下内容。

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news", "last_success": null }
  }
}
```

采集器每五分钟检查一次财联社。`history` 表示该来源支持下载历史快讯。`last_success` 记录上一次成功轮询的时间，即使那次没有新文章。

### 5 分钟示例 · 核对 Agent 当时能看到什么

**1. 在终端二读取最近保存的快讯**

```sh
finance-mcp news_read source=cls limit=5
```

`items` 最多返回五条快讯，这次读取会保留原订阅进度。如果列表为空，先[查看上次采集情况](https://flowllm-ai.github.io/finance-mcp/docs/zh/troubleshooting/)，再决定是否需要补采。

**2. 改变回放时间**

假设一条快讯 10:00 发布，10:03 首次收到，10:09 又收到更正。用[离线回放脚本](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/)中的两条模拟记录，就可以复现下表。时间均为北京时间。

| 截止时刻 | 查询结果 | 原因 |
| --- | --- | --- |
| 10:02 | `insufficient_history` | 本地还没收到任何记录 |
| 10:05 | `Original` | 10:03 收到了原稿 |
| 10:10 | `Correction` | 10:09 收到了更正稿 |

**3. 按接收顺序读取两个版本**

回放脚本先返回原稿的游标 `20261215:1`，再返回更正稿的游标 `20261215:2`。每处理完一页，保存 `next_cursor`，下次就能[从这里继续读](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)。

在终端二，用显式游标从自己的存档开头读两条记录。这样会保留所有具名订阅者的进度。

```sh
finance-mcp news_read_changes source=cls 'cursor=""' limit=2
```

## 🔌 将 Finance MCP 接入你的 Agent

从[中文 Skill](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) 和[英文 Skill](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) 中任选一份，保存到 Agent 技能目录下的 `finance-mcp/SKILL.md`。重新加载技能，再[选择接入方式](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/)。

| 接入方式 | 如何验证 |
| --- | --- |
| 命令行 | 在 Agent 的终端运行 `finance-mcp health_check` |
| MCP | 连接 `http://127.0.0.1:8080/mcp`，用 `{"source":"cls","limit":5}` 调用 `news_read` |

> 请列出最近保存的五条财联社快讯，附上发布时间和原文链接。保留我的阅读进度。如果存档为空，请明确告诉我。

确认 Agent 调用的是 `news_read`，再把回答和终端里的结果对照。[比较四种调用方式](https://flowllm-ai.github.io/finance-mcp/zh/#examples) · [接口示例](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/)

## 🔎 Finance MCP 如何工作？

### 按问题选择数据源

先查看[目录中的 300 项数据与接口](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)。[插件清单](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/plugins/finance/plugin.yaml)把 Job、数据源和采集时间表关联起来。

| 数据 | 示例 | 查询前先确认 |
| --- | --- | --- |
| [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)和[财经日历](https://flowllm-ai.github.io/finance-mcp/docs/zh/calendars/) | `cls`、`fed`、`fomc_calendar` | 只看计划发布日期，无法判断实际收到快讯的时间 |
| [比特币](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) | `binance_1min`、`binance_daily` | 分钟数据按 UTC 分区，日线按北京时间划分 |
| [原油和贵金属](https://flowllm-ai.github.io/finance-mcp/docs/zh/commodities/) | `wti_daily`、`metals_spot`、`metals_daily` | WTI 使用观测日期，贵金属日线需要 `GOLD_API_KEY` |
| [Tushare](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/catalog/) | `daily`、`fund_daily`、`cn_cpi` | 核对账号权限、交易日期或报告期 |

### 发现和补齐缺口

BTC 的一个完整 UTC 日有 1,440 根已收盘分钟线。如果某一分钟重复了，行数正确也可能少一根。先逐个核对时间戳，补采后再查一次。

<img src="docs/figure/readme-repair.svg" width="100%" alt="UTC 12:03 缺一根，补采当天，再核对 1,440 个不同的分钟时间点。">

<details>
<summary>检查一个完整的 BTC 交易日，补采缺失的分钟线</summary>

结束日期不包含在内。先看 `complete` 和 `days`。

```sh
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

发现缺口时，把[运维配置示例](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml)保存为 `operations.yaml`，只保留 `market_download` 的覆盖项。在服务启动目录运行下面的命令，它会访问 Binance，按 `open_time` 合并重叠记录。完成后重新运行上面的覆盖检查。

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
```

查询按北京时间划分的最近七天日线时，读取单独采集的日线数据集。

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
```

</details>

### 还原截止时刻的记录

今天补采可以找回一条快讯的内容。想知道某个版本当时是否已经进入本地存档，还得查它的接收时间。

<img src="docs/figure/readme-skill.svg" width="100%" alt="10:05 只能使用 10:03 收到的原稿，更正稿 10:09 才到。">

<details>
<summary>在保留了财联社修订记录的工作区中查询 10:05 的快照</summary>

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

这次查询保留阅读进度。日期范围内没有匹配结果和本地没有历史记录[含义不同](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/)。

</details>

<details>
<summary>按交易日历核对 Tushare 日线分区</summary>

选择一个已收盘的交易日。把[运维配置示例](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml)保存为 `operations.yaml`，只保留下文需要的 Tushare 覆盖项。在服务端设置 `TUSHARE_TOKEN`，两个终端设置相同的 `FINANCE_MCP_TOKEN`。持有服务令牌的客户端可以调用全部公开 Job。

先停止自己启动的服务，再在终端一执行 `finance-mcp start config=operations.yaml`。以下下载会消耗账号额度。在终端二依次运行。

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

`complete` 为真表示文件通过摘要校验，且没有标记出的记录冲突。还需要单独核对交易日、证券名单和行数。详见 [Tushare 首次查询](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/)。

</details>

结束后，在服务启动目录查看状态并停止自己的服务。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

## 🤝 社区与贡献

发现快讯更正、行情缺口或单位异常？欢迎[分享能复现的数据案例](https://flowllm-ai.github.io/finance-mcp/zh/contributing/)，附上来源、日期、时区、查询条件和预期结果。[提交问题](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose)前请移除凭据和私有数据。

## 📚 文档

| 我想做什么 | 阅读入口 |
| --- | --- |
| 第一次查询 | [概览](https://flowllm-ai.github.io/finance-mcp/docs/zh/) · [安装与启动](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) · [离线回放](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/) |
| 读懂一条记录 | [目录](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/) · [数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/) · [新闻](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/) · [BTC](https://flowllm-ai.github.io/finance-mcp/docs/zh/klines/) |
| 使用 Tushare | [数据避坑手册](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/) · [首次查询](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/overview/) · [时间表](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/schedule/) · [实时分钟](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/realtime/) · [版本管理](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/storage/) |
| 运维采集服务 | [补采](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/) · [配置](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/) · [工作区](https://flowllm-ai.github.io/finance-mcp/docs/zh/workspace/) · [部署](https://flowllm-ai.github.io/finance-mcp/docs/zh/maintenance/) |
| 扩展系统 | [Job 参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [调用接口](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/) · [架构](https://flowllm-ai.github.io/finance-mcp/docs/zh/architecture/) · [Python 数据访问](https://flowllm-ai.github.io/finance-mcp/docs/zh/data/) |

## 👥 贡献者

感谢所有[贡献代码、文档和实际数据核验案例的伙伴](https://github.com/FlowLLM-AI/finance-mcp/graphs/contributors)。

## ⚖️ 许可证

Finance MCP 使用 [Apache License 2.0](https://github.com/FlowLLM-AI/finance-mcp/blob/main/LICENSE)。
