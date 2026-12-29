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

**10:05 的 Agent 能知道什么？** 一条快讯 10:00 发布，10:03 存入本地，10:09 收到更正。回到 10:05 查询，只能看到原稿。订阅这条快讯的变更，则会依次读到两个版本。

**Finance MCP** 定时采集财经快讯、发布日历和行情，把记录保存在本地。你和 Agent 可以通过 CLI、HTTP、MCP 或 Python 查询同一份数据，核对当时收到了什么、何时收到、还缺哪些记录。

[离线回放这条快讯](https://flowllm-ai.github.io/finance-mcp/docs/zh/replay/) · [启动服务](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [跟踪一条数据](https://flowllm-ai.github.io/finance-mcp/docs/zh/lifecycle/)

<img src="docs/figure/readme-catalog.svg" width="100%" alt="300 项数据与接口。10:05 的快照选中财联社原稿。BTC 覆盖检查发现 UTC 12:03 缺了一根分钟线。">

## ✨ 为什么用 Finance MCP？

| 要弄清的问题 | 怎么核对 |
| --- | --- |
| 哪个数据源覆盖我要的标的？ | 按代码、机构或接口名搜索[目录中的 300 项数据与接口](https://flowllm-ai.github.io/finance-mcp/docs/zh/sources/)，核对更新频率、时区和权限。 |
| 下载完整吗？ | [检查覆盖范围](https://flowllm-ai.github.io/finance-mcp/docs/zh/downloads/)，定位缺失的 BTC 分钟线。Tushare 历史分钟下载中断后，可复用校验通过的小批次。 |
| 行数对了，数据就对吗？ | 有些 15 分钟线一根没少，成交量却放大了约 100 倍。Finance MCP 用日线复核当天的合计值。[避坑手册](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/pitfalls/)列出了样本和适用范围。 |
| 如何让 Agent 自己核对答案？ | [Agent Skill](https://flowllm-ai.github.io/finance-mcp/docs/zh/agents/) 指导查询与校验。[数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)讲解快讯修订、跨日行情和回测时点。 |

## 📰 最新动态

**Tushare**　[历史分钟线](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/stocks/)保留交易当天的代码。[实时分钟](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/realtime/)可合并补采记录，或只列出截至指定分钟已成交的证券。[集合竞价](https://flowllm-ai.github.io/finance-mcp/docs/zh/tushare/storage/)可按股票和 ETF 名单重新分类。

## 🚀 快速开始

在 Linux 或 macOS 上使用 Python 3.11 及以上版本。打开两个终端，使用同一个 Python 环境。

### 1. 安装 Finance MCP

在终端 A 任选一种方式，都会安装 `reme-app` 和内置的 `finance` 插件。插件提供新闻、行情和 Tushare 数据。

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

### 2. 在终端 A 启动服务

默认开启 19 个定时任务。启动后会联网采集并写入 `.finance-mcp/resource/`。配置 `TUSHARE_TOKEN` 后会使用对应账号的额度。缺少上游密钥时跳过依赖它的采集。启动前可先[配置权限和调度](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)。

只查已有数据时，直接运行 `finance-mcp run news_read source=cls limit=5`。用 `finance-mcp config check` 可离线检查默认配置。

```sh
finance-mcp start
```

保持终端 A 运行。

### 3. 在终端 B 验证服务

进入相同目录，执行 `finance-mcp health_check`，确认 `"ready": true`。CLI 默认连接 `http://127.0.0.1:8080`。查目录无需等首批新闻下载完成。

```sh
finance-mcp news_catalog --json
```

**加 `--json` 后的响应节选**　此处以初始工作区为例。CLI 默认只输出 `answer`。`cls` 显示每五分钟轮询一次，支持历史下载。

```json
{
  "answer": {
    "cls": { "interval_minutes": 5, "history": true, "type": "news", "last_success": null }
  }
}
```

### 试一试 · 读 5 条财联社快讯

```sh
finance-mcp news_read source=cls limit=5
```

`items` 最多包含 5 条快讯。如果为空，查看上面目录响应中的 `answer.cls.last_success`。空值表示没有成功采集的记录，有时间戳也可能只是一次返回零条的成功轮询。先[排查空结果](https://flowllm-ai.github.io/finance-mcp/docs/zh/troubleshooting/)，再决定是否补采。

这次查询会保留阅读进度。要接着体验 Agent，请保持终端 A 运行。只试用到这里时，在启动目录执行 `finance-mcp daemon stop`。订阅每次修订请看 [`news_read_changes`](https://flowllm-ai.github.io/finance-mcp/docs/zh/news/)。

[完整快速开始](https://flowllm-ai.github.io/finance-mcp/docs/zh/quickstart/) · [端口与鉴权](https://flowllm-ai.github.io/finance-mcp/docs/zh/configuration/)

## 🤝 将 Finance MCP 接入你的 Agent

将[中文版 SKILL.md](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)保存到 Agent 技能目录下的 `finance-mcp/SKILL.md`，再重新加载技能。[英文版](https://github.com/FlowLLM-AI/finance-mcp/blob/main/finance_mcp/builtin/skills/finance-mcp/SKILL.md) 使用相同的技能名，两种语言任选一份安装。

保持服务运行，在 Agent 的终端执行 `finance-mcp health_check`。确认 `ready` 为 `true` 后，在新会话中试试这句话。

> 用 Finance MCP 查看本地最近 5 条财联社快讯，列出发布时间和原文链接。保留我的阅读进度。如果还没有数据，请告诉我。

使用 MCP 时，连接 `http://127.0.0.1:8080/mcp`，调用 `news_read`，参数为 `{"source":"cls","limit":5}`。

CLI 默认通过 HTTP 读取服务端文件，MCP 使用同一个服务端工作区。Python SDK 和 `finance-mcp run` 使用本地文件。跨机器补采前请先确认目标工作区。

[对照四种调用示例](https://flowllm-ai.github.io/finance-mcp/zh/#examples) · [接口参考](https://flowllm-ai.github.io/finance-mcp/docs/zh/api/)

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

若 `complete` 为假，查看 `days`。将[运维示例](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml)保存为 `operations.yaml`，只开放 `market_download`。在启动目录执行以下本地命令联网补采，然后重新检查覆盖范围。

```sh
finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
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

将[运维配置示例](https://github.com/FlowLLM-AI/finance-mcp/blob/main/docs/examples/operations.yaml)保存为 `operations.yaml`，仅保留下文的 Tushare 操作。在服务端设置 `TUSHARE_TOKEN`，并在两个终端设置相同的 `FINANCE_MCP_TOKEN`。如果之前启动的服务仍在运行，请先在原启动目录执行 `finance-mcp daemon stop`，再用 `finance-mcp start config=operations.yaml` 启动新配置。把示例日期统一换成一个已收盘交易日。下载会消耗额度。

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
