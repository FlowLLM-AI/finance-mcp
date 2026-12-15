# 采集与回补

[English](../en/collection.md)

用[手动配置](../../examples/manual.yaml)采集一个区间。该配置关闭自动下载，保留事件投递。服务端和客户端使用相同的 `FLOWLLM_TOKEN`。采集 Tushare 数据时，服务端还需要 `TUSHARE_API_TOKEN`。

```sh
finance-mcp start config=examples/manual.yaml
```

## 保存一天快讯

另开一个终端，创建请求键并保留完整响应。未指定时区的日期按上海时间解释。区间包含第一天零点，不包含次日零点。

```sh
REQUEST_KEY=$(python -c 'import uuid; print(uuid.uuid4().hex)')
REPLY=$(finance-mcp collect connector=cls mode=backfill start=2026-01-01 end=2026-01-02 request_key="$REQUEST_KEY")
printf '%s\n' "$REPLY"
```

响应丢失时，用相同请求键和参数重试。修改区间时换新键。最近两天可用 `days=2` 替代起止日期。使用 `mode=incremental` 时省略这三个字段。

## 检查采集结果

```sh
RUN_ID=$(printf '%s\n' "$REPLY" | python -c 'import json, sys; print(json.load(sys.stdin)["metadata"]["run_id"])')
finance-mcp collection_get run_id="$RUN_ID" cursor=0
finance-mcp data_list connector=cls start=2026-01-01 end=2026-01-02
finance-mcp inbox_list
```

`collect` 等待本次运行结束。已受理的采集会返回 `metadata.run_id`，参数校验失败时可能没有运行记录。用 `collection_get` 查看 `answer.metadata.status`、`covered` 和 `gaps`。`answer.delivery` 只表示事件投递状态，无法证明数据完整。

| 状态 | 含义 |
| --- | --- |
| `succeeded` / `unchanged` | 区间完整覆盖，前者产生了新版本，后者没有。 |
| `partial` / `failed` | 检查 `gaps` 和 `error`。用新键回补相同固定区间，可跳过已覆盖部分。 |
| `cancelled` | 取消后保留已提交的页面。 |

Worker 重启会打断进程内采集。恢复步骤会结算中断的运行，并保留已提交页面。要复查已覆盖区间的修订，使用新请求键和 `rescan=true` 回补。详见[来源规则](sources.md)和[定时配置](configuration.md)。
