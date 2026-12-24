# Finance MCP 中文文档

[English](../en/index.md)

面向 AI Agent 的统一金融数据基础设施。

- [找数据](sources.md) 按标的、机构或接口名搜索 300 项数据与接口。
- [管下载](downloads.md) 设置更新计划，定位缺失日期，中断后继续采集。
- [用对数据](field-notes.md) 让 Agent 在分析前核对修订、时区与覆盖范围。
- [排查数据异常](tushare/pitfalls.md) 用实际案例核对证券代码、成交量、空值和冲突。

## 按问题选择数据

| 要解决的问题 | 从这里开始 | 使用前先确认 |
| --- | --- | --- |
| 哪些市场支持采集？ | [Tushare 的 286 个接口](tushare/catalog.md) · [各市场指南](tushare/overview.md) | 55 项有专用规则，231 项按参数请求，需核对账号权限 |
| BTC 昨天收盘价是多少？ | [BTC 分钟线与官方日线](klines.md) | 只比较同一时区已收盘的日线 |
| 为什么昨天没有报价？ | [WTI、黄金和白银](commodities.md) | 先核实实际报价日和历史数据密钥 |
| 回测时已经能看见这条新闻吗？ | [新闻与修订](news.md) · [发布日历](calendars.md) | 区分预告、实际发布和本地收到的时间 |

## 开始采集

按[快速开始](quickstart.md)安装。终端 A 启动服务，终端 B 运行 `finance-mcp news_catalog`。默认开启 19 个任务，启动前先核对密钥和额度。

- [配置定时任务](configuration.md) · [查看 Tushare 时间线](tushare/schedule.md) · [免密 SSH 部署与维护](maintenance.md)
- [检查工作区与补缺](workspace.md) · [定位 Tushare 分区](tushare/workspace.md)
- [安装或生成 Agent Skill](agents.md) · [查任务参数](tools.md) · [选择客户端](api.md)

## 开发与贡献

从[应用架构](architecture.md)跟踪一次调用。在 [Tushare 组件](data.md)中查看手动下载和定时任务如何共享请求额度。

也欢迎单独[贡献一条数据使用经验](../../CONTRIBUTING_ZH.md)。[返回项目首页](../../README_ZH.md)。
