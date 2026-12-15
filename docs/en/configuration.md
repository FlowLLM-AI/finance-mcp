# Configuration and schedules

[中文](../zh/configuration.md)

[Application defaults](../../finance_mcp/builtin/config/default.yaml) define sources and tools. [Collection jobs](../../finance_mcp/builtin/config/collection.yaml) load only with the `collection` preset. A YAML file overrides the selected presets.

| Mode | Configuration | Behavior |
| --- | --- | --- |
| Local | `finance-mcp start` | Read notes and saved data. No scheduled downloads. |
| Reader | [reader.yaml](../../examples/reader.yaml) | The reader token grants access to `daily` through three query jobs. |
| Manual | [manual.yaml](../../examples/manual.yaml) | Trigger authenticated downloads and inspect runs. Recovery and event delivery stay active. |
| Scheduled | [scheduled.yaml](../../examples/scheduled.yaml) | Run the collection preset, expose status and inbox queries. |

## Environment

Set these in the process environment. The [example file](../../example.env) lists the variable names. Keep real values out of source files, command history and Markdown.

| Variable | Purpose |
| --- | --- |
| `FLOWLLM_URL` | Remote CLI endpoint, default `http://127.0.0.1:8080`. |
| `FLOWLLM_TOKEN` | Admin credential on the server. The CLI sends its value as a bearer token. |
| `FINANCE_READER_TOKEN` | Limited token on a server using the reader example. |
| `TUSHARE_API_TOKEN` | Tushare downloads on the service host. |
| `DASHSCOPE_API_KEY` | DashScope web search on the service host. |

For the reader example, set `FINANCE_READER_TOKEN` on the server. In the client environment assign that reader value to `FLOWLLM_TOKEN`. Only the administrator should have the server’s admin token. A restricted caller can inspect or acknowledge only its own runs within the granted connectors.

## Schedules

```sh
finance-mcp start config=examples/scheduled.yaml
```

Schedules use Asia/Shanghai. On startup the news and daily jobs each fill the newest missing history batch. During a tick they refresh recent data and then backfill one batch. Default batches span at most seven days.

| Job | When | Work |
| --- | --- | --- |
| `cls_updates` | Minute 5 of each hour | News, 60-day history target |
| `daily_updates` | Weekdays at 16:30 | Seven days of closed daily partitions, excluding today |
| `resource_cleanup` | 03:00 daily | Preview only for `cls` |
| `deliver_events` | Startup and every minute | Recover interrupted runs and retry pending events |

Stored copies live under `.finance-mcp/resource/`. Set `workspace_dir` to reuse a workspace from a different launch directory. Cleanup requires explicit retention, replayable copies, verified contents and consumed events.
