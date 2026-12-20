---
name: finance-mcp
description: Query financial news, calendars, BTC, commodities and Tushare data with Finance MCP. Check coverage and download missing records. 通过 CLI 或 MCP 查询快讯、日历和行情，检查缺口并按需补采。
---

# Finance MCP

## Language · 语言

Follow the user's language. For a guide scoped to the current account, run **one** command below. Use the requested language first, otherwise match the conversation. Omit `language` to use the service's `skill.language` (default `en`).

按用户指定或当前对话的语言回答。需要当前账号的调用指南时，选下面一条命令。省略 `language` 时使用服务的 `skill.language`，默认英文。

```sh
finance-mcp build_skill language=zh
finance-mcp build_skill language=en
```

## Connect · 连接

Use the running service. Set `FLOWLLM_URL` for a custom address (default `http://127.0.0.1:8080`). Keep `FLOWLLM_TOKEN` in the client environment. Check `answer.ready` and available commands.

优先使用已有服务。自定义地址用 `FLOWLLM_URL`，鉴权令牌 `FLOWLLM_TOKEN` 放在客户端环境中，禁止输出。检查 `answer.ready` 和可用命令。

```sh
finance-mcp health_check
finance-mcp help
```

If a local service is needed, run `finance-mcp start` in the workspace parent and keep it running. Default schedules contact providers and may consume quota. Only stop your own instance with `finance-mcp daemon stop` in the launch directory.

需要本机服务时，在工作区父目录运行 `finance-mcp start` 并保持运行。默认启动时会联网采集，可能消耗额度。仅按需在原目录执行 `finance-mcp daemon stop` 停止自己启动的实例。

## Read saved data · 查目录和读取

Choose the relevant group. Start with the catalog. Ordinary reads use saved data. Check `success` before reading `answer`.

按问题选择一组命令。先查目录，再读已有数据。普通查询无需下载。先检查 `success`，成功时读取 `answer`。

### News and calendars · 新闻和日历

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:05:00+08:00
```

Read `answer.items`. Use a timezone-aware `as_of` for history. A named `consumer` advances immediately. For manual acknowledgement, start with `'cursor=""'` and save `answer.next_cursor` after processing. Choose one subscription mode and omit dates and cutoffs.

快讯在 `answer.items`。历史回看用带时区的 `as_of`。保留进度时省略 `consumer`，传入后读取即推进。需处理后确认时用 `'cursor=""'` 开始，处理成功后保存 `answer.next_cursor`。两种订阅互斥，均不能带日期或截止时间。

### Markets · 行情

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

Read `answer.rows`. Check `answer.complete` and `answer.days` for gaps. For news and markets use `days` or a range including `start` and excluding `end`. BTC minutes use UTC days and daily bars use Shanghai days.

行情在 `answer.rows`，用 `answer.complete` 和 `answer.days` 查缺口。新闻和行情用 `days` 或日期区间，包含 `start`，排除 `end`。BTC 分钟线按 UTC 日查询，日线按北京时间查询。

### Tushare

```sh
finance-mcp tushare_catalog
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
```

Remote partition checks and reads require authentication. Quote eight-digit dates as strings. For custom queries use the returned `day` as `partition`. Report `answer.partition.status=conflicted` before attempting any join.

远程校验和读取分区需要鉴权。八位日期传字符串，静态表通常省略 `partition`，自定义请求用返回的 `day` 作分区键。若 `answer.partition.status` 为 `conflicted`，先报告冲突，暂停合并或计算。

## Download and verify · 下载和补缺

Only request updates or live quotes when needed and authorized. Provider keys belong on the server. Choose a command and replace the sample dates and symbols.

需要更新且有权限时，选择一条命令，替换示例日期和标的。上游密钥 `TUSHARE_TOKEN` 和 `GOLD_API_KEY` 由服务端配置。

```sh
finance-mcp news_download 'sources=["cls"]'
finance-mcp market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

Only `cls` supports news backfills. Market `inserted` counts new rows. Tushare counts backwards from and includes `day`. Inspect `metadata.error` and `metadata.failures`, retry recoverable items only and recheck coverage.

新闻仅 `cls` 支持按日期补采。行情的 `inserted` 表示新增行数。Tushare 手动下载从 `day` 当天向前计数。失败时查 `metadata.error` 和 `metadata.failures`，只重试可恢复的失败项，补采后重新校验。

## MCP mapping · MCP 对照

Connect to `/mcp` by default, use a Bearer token if required and check published tool names. Preserve JSON types when translating CLI arguments.

默认连接 `/mcp`，按需提供 Bearer 令牌，以工具列表中的名称为准。保留参数类型。例如 `finance-mcp news_read source=cls limit=5` 对应以下调用。

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

[Job reference](https://flowllm-ai.github.io/finance-mcp/docs/en/tools/) · [Field notes](https://flowllm-ai.github.io/finance-mcp/docs/en/field-notes/) · [任务参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)
