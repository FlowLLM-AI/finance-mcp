---
name: finance-mcp
description: 用 finance-mcp CLI 下载、定时更新和读取本地新闻和日历，下载 Binance 分钟线、日线、WTI 和金银行情和按权限获取 Tushare 数据。包含快讯修订、阅读进度、K 线收盘延迟和跨日读取的数据使用经验。
---

# Finance MCP

已有服务时直接连接。需要启动本机实例时，在数据目录运行 `finance-mcp start` 并保持运行，默认工作区是启动目录下的 `.finance-mcp/`。地址和端口可选，例如 `finance-mcp start service.host=127.0.0.1 service.port=8090`。

- 默认连接 `http://127.0.0.1:8080`，本机未配置鉴权时无需令牌。换端口后在客户端设置服务根地址，例如 `export FLOWLLM_URL=http://127.0.0.1:8090`。监听非回环地址必须启用鉴权。
- 开启鉴权后，在客户端环境中设置 `FLOWLLM_TOKEN`，包括健康检查在内的所有远程调用都需要有效令牌。不要在对话或文件中输出令牌。
- 在另一个终端运行 `finance-mcp health_check`，确认 `answer.ready` 为 `true`。
- 用 `finance-mcp help` 查看可用命令。下文的 CLI 请求使用服务端的数据。若只需本地单次执行，可运行 `finance-mcp start job=news_read source=cls limit=5`。这条命令直接读取当前目录的工作区。
- 只有本次启动的实例才在使用结束后按需执行 `finance-mcp daemon stop`。在服务启动目录执行，若自定义工作区则附上相同的 `workspace_dir`。

先检查返回的 `success`，成功时读取 `answer`，失败时查看 `metadata.error`。指定日期范围时包含 `start` 当天，不含 `end` 当天。`days` 和日期范围二选一。

## 新闻和发布日历

仅查询时直接读本地数据。远程下载和实时报价需鉴权。没有远程权限时，只在用户指定的本地工作区执行单次下载。

```sh
finance-mcp news_catalog
finance-mcp news_download 'sources=["cls","fed","nbs_calendar"]'
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:10:00+08:00
finance-mcp news_read source=cls consumer=desk limit=20
```

仅财联社可按日期补历史。普通查询返回 `answer.items`，每个 ID 一条。具名读者立即推进，按接收顺序读每次变化。下游需要确认后才推进时，用空字符串 `cursor` 开始，处理后自行保存 `next_cursor`。订阅不能指定日期或截止时间。参见[快讯修订与消费](references/news.md)。

## 行情

```sh
finance-mcp market_catalog
finance-mcp market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

下载返回各标的结果列表，`rows` 含重叠行，`inserted` 只计新增。分钟线按 UTC 存，日线按北京时间划日。昨日涨跌比较最近两根完整日线。今日涨跌使用 `closed=false` 的实时日线与今日开盘价。油价显示实际报价日。金银默认关闭。参见[收盘与跨天读取](references/market.md)。

## 定时更新

只启用需要的批次。启动后会立即访问数据源，已有实例先确认能否重启。新闻每 5 分钟检查到期来源，日历每天 06:05 更新。BTC 分钟线每分钟更新，日线每天 00:05 更新，08:10 校验。WTI 每天 08:05 和 20:05 更新。均为北京时间。

```sh
finance-mcp start jobs.news_poll_cron.enabled=true jobs.news_calendar_cron.enabled=true jobs.market_minutes_cron.enabled=true jobs.market_daily_cron.enabled=true jobs.market_check_cron.enabled=true
```

## MCP 示例

连接服务的 `/mcp`，鉴权时提供 Bearer 令牌。

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

## Tushare 行情

[使用提醒 · 权限、开盘快照、缺口和版本](references/tushare.md)

先调用 `finance-mcp tushare_catalog` 核对参数与实时标记。远程下载和查询要求鉴权，服务端单独配置 `TUSHARE_TOKEN`。只请求需要的数据，先检查本地分区。

```sh
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

MCP 对应 `tushare_read`，参数 `{"dataset":"daily","partition":"20261218","limit":5}`。`day` 为含当日的截止日期，`days` 向前计数。自定义参数下载后，用返回的 `day` 作分区键。读取失败时检查 `metadata.error`，批量下载的失败明细在 `metadata.failures`。
