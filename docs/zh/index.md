# Finance MCP 中文文档

[English](../en/index.md)

面向 AI Agent 的金融数据 MCP 服务，支持采集与本地持久化。

按[快速开始](quickstart.md)的三步安装 Finance MCP，在终端 A 运行 `finance-mcp start`，在终端 B 执行 `finance-mcp cls_news_read limit=5` 读取已保存的快讯。每一步都有参数表和示例。

## 按任务选指南

| 想做什么 | 从哪里开始 |
| --- | --- |
| 采集 Tushare | [下载指南](tushare/overview.md) · [接口清单](tushare/catalog.md) · [时间线](tushare/schedule.md) |
| 选择客户端 | [四种接入方式](api.md)，用 CLI、MCP、HTTP 和 Python SDK 查询同一批快讯 |
| 接入 Agent | [生成 Skill、安装技能与调用验证](agents.md) |
| 看最新快讯或接着上次读 | [财联社快讯](news.md)，了解修订、排序和每个读者的阅读进度 |
| 用 pandas 读取某个交易对 | [Binance 分钟线](klines.md)，了解收盘时间、UTC 分区和重叠下载 |
| 查数据使用经验 | [快讯发布时间与修订](../../finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) · [K 线收盘延迟与跨日读取](../../finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) |
| 查参数、默认值和错误 | [任务参考](tools.md)，按任务核对输入和返回字段 |
| 让本地文件持续更新 | [配置与调度](configuration.md)，设置工作区、定时任务、服务权限和停机方式 |

## 开发与贡献

从[应用架构](architecture.md)跟踪一次调用。在 [Tushare 组件](data.md)中查看手动下载和定时任务如何共享请求额度。

也欢迎单独[贡献一条数据使用经验](../../CONTRIBUTING_ZH.md)。[返回项目首页](../../README_ZH.md)。
