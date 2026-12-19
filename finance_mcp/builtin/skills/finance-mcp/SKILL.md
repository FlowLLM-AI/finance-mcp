---
name: finance-mcp
description: 用 finance-mcp CLI 下载、定时更新和读取本地财联社快讯，下载 Binance 现货分钟线和按权限获取 Tushare 数据。包含快讯修订、阅读进度、K 线收盘延迟和跨日读取的数据使用经验。
---

# Finance MCP

已有服务时直接连接。需要启动本机实例时，在数据目录运行 `finance-mcp start` 并保持运行，默认工作区是启动目录下的 `.finance-mcp/`。地址和端口可选，例如 `finance-mcp start service.host=127.0.0.1 service.port=8090`。

- 默认连接 `http://127.0.0.1:8080`，本机未配置鉴权时无需令牌。换端口后在客户端设置服务根地址，例如 `export FLOWLLM_URL=http://127.0.0.1:8090`。监听非回环地址必须启用鉴权。
- 开启鉴权后，在客户端环境中设置 `FLOWLLM_TOKEN`，包括健康检查在内的所有远程调用都需要有效令牌。不要在对话或文件中输出令牌。
- 在另一个终端运行 `finance-mcp health_check`，确认 `answer.ready` 为 `true`。
- 用 `finance-mcp help` 查看可用命令。下文的 CLI 请求使用服务端的数据。若只需本地单次执行，可运行 `finance-mcp start job=cls_news_read limit=5`。这条命令直接读取当前目录的工作区。
- 只有本次启动的实例才在使用结束后按需执行 `finance-mcp daemon stop`。在服务启动目录执行，若自定义工作区则附上相同的 `workspace_dir`。

先检查返回的 `success`，成功时读取 `answer`，失败时查看 `metadata.error`。指定日期范围时包含 `start` 当天，不含 `end` 当天。`days` 和日期范围二选一。

## 财联社快讯

[使用提醒 · 发布时间、修订与消费](references/cls_news.md)

要看最新快讯，先下载再查询。只查本地存量时直接读取。

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=10
```

首次下载最近 24 小时，之后增量更新。按北京时间写入 `resource/cls_news/YYYYMMDD.jsonl`。同一 `news_id` 的修订保留原行号。下载返回新增、更新和未变化的数量，正文在读取结果的 `answer.items` 中。

```sh
# 回刷含今天在内的 7 个自然日
finance-mcp cls_news_download days=7

# 按北京时间查询 12 月 15 日的快讯
finance-mcp cls_news_read start=2026-12-15 end=2026-12-16 limit=20

# 为指定消费者读取下一批未读快讯
finance-mcp cls_news_read consumer=reme limit=50
```

普通查询省略 `consumer`，按发布时间从新到旧返回，默认 50 条。只有用户需要持续消费时才传固定的消费者名。带 `consumer` 时按日期从早到晚、按文件行号读取，成功后立即更新同目录的 `cursors.json`。下游处理失败时，再次调用可能已经是下一批。

## Binance 现货 1 分钟 K 线

[使用提醒 · 收盘延迟与跨天读取](references/binance_klines.md)

```sh
# 默认交易对 BTCUSDT，首次下载最近 24 小时
finance-mcp binance_klines_download

# 回刷 ETHUSDT 最近 7 × 24 小时
finance-mcp binance_klines_download symbol=ETHUSDT days=7

# 回刷指定 UTC 日期
finance-mcp binance_klines_download symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

只保存已收盘的 K 线。增量下载重叠 5 分钟，按开盘时间合并。按 UTC 日期保存到 `resource/binance_klines/{symbol}/YYYY/MM/DD.parquet`。`answer.rows` 包含重叠行，`answer.files` 只列出本次改写的文件，路径相对于交易对目录。

## 定时更新

需要持续更新时，在启动服务时加入定时参数。已有实例请先确认是否可以重启。以下命令同时启用两项任务，单独启用时只保留对应参数。

```sh
finance-mcp start jobs.cls_news_cron.enabled=true jobs.binance_klines_cron.enabled=true
```

启动时各下载一次，随后财联社每 5 分钟、BTCUSDT 每分钟更新。每次定时触发后随机等待 0～5 秒。

## MCP 示例

用 MCP 客户端通过 Streamable HTTP 连接服务根地址下的 `/mcp`，默认是 `http://127.0.0.1:8080/mcp`。默认本机服务无需令牌。如果服务端开启了鉴权，客户端使用 Bearer 认证。下面是查询最近 5 条已下载快讯的 `tools/call` 参数。

```json
{"name": "cls_news_read", "arguments": {"limit": 5}}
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
