# 排查空结果和缺口

[English](../en/troubleshooting.md)

先在客户端所在终端运行以下命令。它们访问运行中的服务，不改变阅读进度。

```sh
finance-mcp health_check
finance-mcp help name=news_read
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

## 连的是预期服务吗？

| 现象 | 核对什么 | 下一步 |
| --- | --- | --- |
| 连接失败 | 在启动目录查 `finance-mcp daemon status` | 让 `FINANCE_MCP_URL` 与[配置](configuration.md)中的主机和端口一致 |
| 鉴权失败 | 确认两端使用同一个服务令牌 | 客户端配置 `FINANCE_MCP_TOKEN`。上游密钥留在采集端 |
| 目录正常，找不到任务 | 检查 `finance` 插件和任务的 `expose` 设置 | 默认服务对 Tushare 只开放目录。[按需开放最少的任务](tushare/overview.md) |
| SDK 和 CLI 结果不同 | 比较 SDK 工作区和服务使用的绝对路径 | 让 SDK 读取[同一份文件](api.md)，或连接目标服务 |

## 空结果符合预期吗？

- `ready=true` 说明服务可以响应。若 `cls.last_success` 为空，先查[调度](configuration.md)和上游错误。
- 最近一次采集成功也可能返回零行。去掉日期条件，再逐项加回。`end` 不含当天。`as_of` 要注明时区。
- `insufficient_history` 表示截止时刻该来源还没有任何接收记录。可以[离线复现](replay.md)。
- 具名读者读完后也会得到空页。改用 `news_read` 查看快照，不会推进游标。

## 如何验证修复？

| 证据 | 下一步核对 |
| --- | --- |
| 快讯出现 `possible_gap` | 查[能否下载历史](news.md)，对比相邻两次轮询 |
| BTC 缺分钟 | 定向补采后，按相同 UTC 区间[复查覆盖](downloads.md) |
| Tushare 视图为空 | 再次请求前，核对分区、名单和[视图要求](tushare/storage.md) |
| 批次部分失败 | 加 `--json` 查看 `metadata`，在[额度](tushare/limits.md)内只重试失败项 |

反馈问题时，请附上任务名、脱敏参数、时区、状态和预期结果，去掉令牌和下载的原始记录。
