# Finance MCP 中文文档

[English](../en/index.md)

Finance MCP 是一个面向 AI Agent 的金融数据服务，提供行情与新闻的采集、本地存储及数据使用经验。

按[快速开始](quickstart.md)在终端 A 运行 `finance-mcp start`，在终端 B 执行 `finance-mcp health_check`。默认地址是 `http://127.0.0.1:8080`，MCP 连接 `/mcp`。本机免鉴权，配置令牌后所有远程调用都要提供 token。

## 按任务选指南

| 想做什么 | 从哪里开始 |
| --- | --- |
| 选择客户端 | [四种接入方式](api.md)，用 CLI、MCP、HTTP 和 Python SDK 查询同一批快讯 |
| 接入 Agent | [生成 Skill、安装技能与调用验证](agents.md) |
| 看最新快讯或接着上次读 | [财联社快讯](news.md)，了解修订、排序和每个读者的阅读进度 |
| 用 pandas 读取某个交易对 | [Binance 分钟线](klines.md)，了解收盘时间、UTC 分区和重叠下载 |
| 查数据使用经验 | [快讯发布时间与修订](../../finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) · [K 线收盘延迟与跨日读取](../../finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) |
| 查参数、默认值和错误 | [任务参考](tools.md)，按任务核对输入和返回字段 |
| 让本地文件持续更新 | [配置与调度](configuration.md)，设置工作区、定时任务、服务权限和停机方式 |

## 开发与贡献

从[应用架构](architecture.md)跟踪一次调用。新数据源需要逐页保存进度或保留多个版本时，再看[自定义连接器](data.md)。

也欢迎单独[贡献一条数据使用经验](../../CONTRIBUTING_ZH.md)。[返回项目首页](../../README_ZH.md)。
