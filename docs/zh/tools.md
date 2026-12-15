# 工具参数

[English](../en/tools.md)

服务启动后可用 `finance-mcp help name=data_list` 查看参数结构。HTTP 使用 `POST /任务名` 和 JSON 对象。MCP 使用相同参数。远程采集和收件箱操作需要[手动配置](../../examples/manual.yaml)和身份验证。

## 应用任务

| Job | 必填 | 可选 | 返回值或效果 |
| --- | --- | --- | --- |
| `data_notes` | — | `provider`, `dataset`, `language` | 数据目录或 Markdown 使用经验。指定数据集时要同时指定来源。默认英文。 |
| `data_list` | `connector` | `start`, `end`, `limit`, `cursor` | 按发布时间倒序列出已保存版本，默认每页 50 条。 |
| `data_read` | `connector`, `source_id`, `revision` | — | 校验指定版本后返回正文。 |
| `dashscope_search` | `query` | — | 需鉴权的网页搜索，返回模型输出及来源信息。 |
| `collect` | `connector`, `request_key` | `mode`, `start`, `end`, `days`, `rescan` | 执行采集并返回本次运行的信息。 |
| `collection_get` | `run_id` | `cursor`, `limit` | 查看结果和投递状态。传 `cursor=0` 读取首批分页摘要。 |
| `inbox_list` | — | `limit`, `unread` | 默认按时间倒序列出未读事件。 |
| `inbox_ack` | `event_id` | — | 确认已消费一条事件。 |
| `cleanup` | `connector` | `dry_run`, `limit` | 默认仅在本地预览，需要保留策略。 |

## 解读结果

`success` 表示调用是否成功。失败时查看 `metadata.error.code`。采集还要检查运行状态，部分完成也可能返回 `success=true`。

新工作区执行 `data_list connector=daily` 会返回以下结果。两组覆盖区间都只展示查询时间范围内的部分。此处省略执行 ID 和耗时。

```json
{
  "success": true,
  "answer": {
    "items": [],
    "next_cursor": null,
    "covered": { "backfill": [], "incremental": [] }
  },
  "metadata": { "job": "data_list", "notes": { "provider": "tushare", "dataset": "daily" } }
}
```

把 `metadata.notes` 传给 `data_notes`，把 `items[i].key` 传给 `data_read`。翻页时保持连接器和筛选条件不变。参见 [SDK 示例](agents.md#python-sdk)。
