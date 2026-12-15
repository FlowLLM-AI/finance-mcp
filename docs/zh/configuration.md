# 配置与调度

[English](../en/configuration.md)

[应用默认配置](../../finance_mcp/builtin/config/default.yaml)定义了来源和工具。启用 `collection` 预设后才会加载[采集任务](../../finance_mcp/builtin/config/collection.yaml)。传入的 YAML 文件可以覆盖预设。

| 模式 | 配置 | 行为 |
| --- | --- | --- |
| 本地 | `finance-mcp start` | 查询经验和本地数据，不自动下载。 |
| 只读 | [reader.yaml](../../examples/reader.yaml) | 只读令牌通过三个查询任务访问 `daily`。 |
| 手动 | [manual.yaml](../../examples/manual.yaml) | 鉴权后手动采集和查询运行状态，保留恢复与事件投递。 |
| 定时 | [scheduled.yaml](../../examples/scheduled.yaml) | 启用定时采集，开放运行状态和收件箱接口。 |

## 环境变量

请在进程环境中设置以下变量。[示例文件](../../example.env)列出了名称。不要将实际凭据写进源码、命令历史或文档。

| 变量 | 用途 |
| --- | --- |
| `FLOWLLM_URL` | CLI 服务地址，默认为 `http://127.0.0.1:8080`。 |
| `FLOWLLM_TOKEN` | 服务端管理员令牌。CLI 使用这个变量发送 Bearer 令牌。 |
| `FINANCE_READER_TOKEN` | 只读配置在服务端使用的受限令牌。 |
| `TUSHARE_API_TOKEN` | 服务端采集 Tushare 数据。 |
| `DASHSCOPE_API_KEY` | 服务端 DashScope 网页搜索。 |

使用只读配置时，服务端设置 `FINANCE_READER_TOKEN`，客户端把只读令牌的值放进 `FLOWLLM_TOKEN`。服务端管理员令牌只交给管理员。受限账号只能查看和确认授权连接器范围内自己的运行记录。

## 调度时间

```sh
finance-mcp start config=examples/scheduled.yaml
```

时区为上海。启动时，新闻和日行情各回补最近的一批历史缺口。每次定时触发先更新近期数据，再回补一批历史。每批默认最多七天。

| Job | 触发时间 | 内容 |
| --- | --- | --- |
| `cls_updates` | 每小时第 5 分钟 | 快讯，目标回补 60 天 |
| `daily_updates` | 周一至周五 16:30 | 最近七个完整自然日的日行情，不含当天 |
| `resource_cleanup` | 每天 03:00 | 只预览 `cls` 清理范围 |
| `deliver_events` | 启动时及每分钟 | 恢复中断的采集，重试待投递事件 |

数据副本位于 `.finance-mcp/resource/`。从不同目录启动时，用 `workspace_dir` 指向同一个工作区。清理需要配置保留期，而且副本必须可重建、校验通过、关联事件已消费。
