# Finance MCP 中文文档

[English](../en/index.md)

面向 AI Agent 的统一金融数据基础设施。

Finance MCP 把快讯、发布日历和行情存进工作区。先用[离线回放](replay.md)看一条快讯如何更正，再用[快速开始](quickstart.md)连接自己的存档。网页[数据目录](sources.md)展示项目支持的接口。当前服务开放了哪些任务，以 `finance-mcp help` 为准。

## 先选一个问题

| 目标 | 第一步 | 核对结果 |
| --- | --- | --- |
| 还原 10:05 当时看到的快讯 | [离线回放](replay.md) | 10:09 的更正没有进入结果 |
| 查询自己的存档 | [安装并启动服务](quickstart.md) | 目录里能查到来源、上次成功时间，再读最多五条快讯 |
| 授权 Agent 查询 | [选择调用方式](api.md)，[安装 Skill](agents.md) | 确认 Agent 保留了阅读进度 |
| 查不到数据 | [排查空结果](troubleshooting.md) | 核对工作区、权限和时间窗口后再决定是否补采 |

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

[跟踪一条数据](lifecycle.md)，从上游请求到落盘，再到客户端读取。

从[应用架构](architecture.md)跟踪一次调用。在 [Tushare 组件](data.md)中查看手动下载和定时任务如何共享请求额度。

也欢迎单独[贡献一条数据使用经验](../../CONTRIBUTING_ZH.md)。
