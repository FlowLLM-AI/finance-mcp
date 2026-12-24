# Finance MCP 中文文档

[English](../en/index.md)

面向 AI Agent 的统一金融数据基础设施。

第一次使用？按[三步教程](quickstart.md)运行 `news_catalog`。看到 `answer.cls.history` 就说明服务能列出财联社来源，首批快讯可能还在下载。

- [快速开始](quickstart.md) 安装、启动服务，读取最近 5 条已保存的快讯。
- [数据指南](sources.md) 查找新闻、日历和行情，确认数据覆盖的日期。
- [Tushare](tushare/overview.md) 下载一个交易日的数据，核对分区和证券名单。
- [下载管理](downloads.md) 设置采集时间，定位和补齐缺失区间。
- [接口参考](api.md) 用 CLI、MCP、HTTP 或 Python 执行同一条查询。
- [开发者](architecture.md) 跟踪请求的执行过程，了解如何新增数据源。

回测前先看[当时能看到哪些数据](field-notes.md)。两张表对不上时，按现象查[Tushare 避坑手册](tushare/pitfalls.md)。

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
