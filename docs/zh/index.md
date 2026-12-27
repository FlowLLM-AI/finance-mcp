# Finance MCP 中文文档

[English](../en/index.md)

面向 AI Agent 的统一金融数据基础设施。

初次使用，请按[快速开始](quickstart.md)查目录、读快讯。已有服务时，可以直接[接入 Agent](agents.md)或[选择调用方式](api.md)。

[数据目录](sources.md)支持按品种、机构和接口查找。回测前先看[当时能看到哪些数据](field-notes.md)。两张表对不上时，按现象查[Tushare 避坑手册](tushare/pitfalls.md)。

## 按问题选择数据

| 要解决的问题 | 从这里开始 | 使用前先确认 |
| --- | --- | --- |
| 哪些市场支持采集？ | [Tushare 的 286 个接口](tushare/catalog.md) · [各市场指南](tushare/overview.md) | 55 项有专用规则，231 项按参数请求，需核对账号权限 |
| BTC 昨天收盘价是多少？ | [BTC 分钟线与官方日线](klines.md) | 只比较同一时区已收盘的日线 |
| 为什么昨天没有报价？ | [WTI、黄金和白银](commodities.md) | 先核实实际报价日和历史数据密钥 |
| 回测时已经能看见这条新闻吗？ | [新闻与修订](news.md) · [发布日历](calendars.md) | 区分预告、实际发布和本地收到的时间 |

## 采集与维护

- 启动前先[选择插件、核对权限和额度](configuration.md)，再查看 [Tushare 时间线](tushare/schedule.md)。
- 数据缺失时，[查看工作区](workspace.md)、[定位 Tushare 分区](tushare/workspace.md)，再[补齐缺口](downloads.md)。
- 用[任务参考](tools.md)确认参数。远程服务的安装、核对与更新见 [SSH 部署与维护](maintenance.md)。

## 开发与贡献

从[应用架构](architecture.md)跟踪一次调用。在 [Tushare 组件](data.md)中查看手动下载和定时任务如何共享请求额度。

也欢迎单独[贡献一条数据使用经验](../../CONTRIBUTING_ZH.md)。[返回项目首页](../../README_ZH.md)。
