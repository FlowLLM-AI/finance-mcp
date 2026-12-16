# 自定义连接器

[English](../en/data.md)

新数据源需要持久保存进度或按记录保留修订版时，可以用 `finance_mcp.components.connector`。下面介绍这套可选协议。财联社和 Binance 内置任务的实际返回值见[任务参考](tools.md)。

连接器由 Step 调用。注册数据任务后，给需要发布的 Job 设置 `enable_serve: true`，重启 `finance-mcp start`，再从另一个终端执行 `finance-mcp help name=任务名` 检查参数。按[四种接入方式](api.md)验证相同输入，并检查令牌角色只看得到允许的目标。

## 选择进度记录方式

| 来源 | 怎么实现 | 进度怎么表示 |
| --- | --- | --- |
| 游标或偏移量 | 实现 `BaseConnector.fetch(request)`，返回 `Page`，没有变化时返回 `None` | `next_cursor` 和 `has_more`，见[页面模型](../../finance_mcp/components/connector/models.py) |
| 时间区间 | 在 [WindowStep](../../finance_mcp/steps/connector/base.py) 中实现 `stream` 和 `fetch_window`，绑定 [TimeWindowConnector](../../finance_mcp/components/connector/time_window.py) | 返回 `WindowPage`，写明已确认的边界 `complete_through`、缺口 `gaps` 和下一页令牌 |

按工作区、连接器实例、数据集和模式隔离进度。筛选条件变化时使用不同的 `stream`。增量和历史回补分别保存进度。回补时会跳过已确认的区间，除非开启 `rescan`。

同一时间段还有下一页时，适配器要返回 `has_more=true` 和新的 `next_token`。如果本轮达到页数上限，下次定时运行会从原时间段的下一页继续。回补时，原时间段与待补区间已无交集就不再使用旧令牌。

## 识别一次修订

`ResourceKey` 由连接器实例名、来源的稳定 ID 和修订版本组成。来源没有版本号时，用稳定的内容计算摘要，排除抓取时间和临时链接。下面的离线示例只在内存里比较这些键。

```python
from finance_mcp.components.connector import ResourceKey, content_revision, unseen

first = ResourceKey("sample_feed", "42", content_revision("draft"))
edited = ResourceKey("sample_feed", "42", content_revision("final"))
assert list(unseen([first, edited, edited], known={first})) == [edited]
```

## 保存一页数据与中断恢复

1. 调用 [collect](../../finance_mcp/components/connector/base.py) 时传入本次调用者的权限范围。[存储和运行日志接口](../../finance_mcp/components/connector/ports.py)分别负责内容和进度。
2. `StorageOp` 保存每条资源。`RunStore` 核对上一版进度后，一起提交整页记录的引用和新进度。`has_more` 为真时，游标必须向前移动。
3. [本地日志](../../finance_mcp/components/connector/journal.py)可根据已提交的页面恢复中断的运行。重放同一次运行会返回已保存的结果，要继续下载则开启新运行。
4. [投递逻辑](../../finance_mcp/components/connector/delivery.py)先保存结束事件，再调用可选的 `EventHook`。接收方按 `event_id` 去重，需要重试时由宿主处理待投递事件。

## 看懂结束事件

下面是模拟的时间窗口示例，第一天已保存，第二天请求超时。核对 `covered` 和 `gaps` 时也要看 `has_more`。只用游标的来源没有这些时间区间字段。

```json
{
  "schema_version": 1,
  "event_id": "collection.finished/0123456789abcdef0123456789abcdef",
  "type": "collection.finished",
  "metadata": {
    "run_id": "0123456789abcdef0123456789abcdef",
    "connector": "sample_feed",
    "mode": "backfill",
    "phase": "manual",
    "status": "partial",
    "started_at": "2026-12-14T08:00:00Z",
    "finished_at": "2026-12-14T08:01:12Z",
    "requested": ["2026-12-12T00:00:00Z", "2026-12-14T00:00:00Z"],
    "covered": [["2026-12-12T00:00:00Z", "2026-12-13T00:00:00Z"]],
    "gaps": [["2026-12-13T00:00:00Z", "2026-12-14T00:00:00Z"]],
    "has_more": false,
    "pages": 1,
    "created": 2,
    "reused": 1,
    "manifest": "runs/0123456789abcdef0123456789abcdef/pages",
    "error": {"code": "TimeoutError", "retryable": true}
  }
}
```

默认关闭清理。给连接器设置 `retention_days` 后，先查看预览结果。[清理逻辑](../../finance_mcp/components/connector/cleanup.py)会检查副本能否重新获取、内容是否未变、是否满足删除条件。

[时间窗口模型](../../finance_mcp/components/connector/windows.py) · [应用架构](architecture.md) · [文档首页](index.md)
