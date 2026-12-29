---
name: finance-mcp
description: 通过 Finance MCP 的 CLI 或 MCP 工具查询财经快讯、发布日历、比特币、大宗商品和 Tushare 数据，检查缺口、补采历史记录或获取实时行情。
---

# 使用 Finance MCP

## 检查服务和权限

优先使用已有服务。只调用 `help` 列出的任务，调用前先查看参数。

```sh
finance-mcp health_check
finance-mcp help
finance-mcp help name=news_read_changes
```

默认连接 `http://127.0.0.1:8080`，用 `FINANCE_MCP_URL` 更换地址。将 `FINANCE_MCP_TOKEN` 放在环境变量中，禁止输出凭据。本机启动时，在工作区父目录运行 `finance-mcp start`。启动会联网并可能消耗额度。只在原目录用 `finance-mcp daemon stop` 停止自己启动的实例。

## 读取已保存的数据

从目录选择来源和标的，按需替换日期。下文使用 CLI 默认输出的字段名。加 `--json` 可查看 `success`、`answer` 和 `metadata`。检查是否成功，说明数据缺口。

### 新闻和发布日历

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:05:00+08:00
finance-mcp news_read_changes source=cls 'cursor=""' limit=5
finance-mcp news_read_changes source=cls consumer=desk limit=5
```

- `news_read` 按发布时间倒序返回 `items`，每篇保留一版，不推进进度。回测用带时区的 `as_of` 排除后来收到的文章和修订。`insufficient_history` 表示截止时刻尚无该来源的接收记录。仅有空列表时说明没有匹配记录，核实日期和采集状态后再下结论。另查公告确认日历事件是否已发生。
- `news_read_changes` 按本地接收顺序返回修订。不加日期筛选，进度模式二选一。传空 `cursor` 开始，处理成功后保存 `next_cursor`，或传 `consumer` 让服务端在返回非空批次时推进进度。独立读者使用不同的名称。

### 市场行情

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

查看 `rows`、`complete` 和 `days` 中的缺口。新闻和行情用 `days` 或日期范围，含 `start`，不含 `end`。比特币分钟线按 UTC 日，日线按北京时间。历史收益排除未收盘的 K 线。

### Tushare

```sh
finance-mcp tushare_catalog
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
```

默认只开放目录。八位日期传字符串，静态表省略 `partition`，自定义查询用返回的 `day`。核对日期、代码和单位。`partition.status` 为 `conflicted` 时先报告冲突，暂停合并。

校验和读取使用同一个 `view`，默认 `raw`。
- 实时分钟用 `combined` 查看补采结果，`traded` 列出截至该分钟有成交的证券。两者都可能含事后补采。检查 `missing` 和实际的 `trade_time`。
- 竞价用 `classified` 区分股票和 ETF，检查 `missing` 和 `unclassified`。
- 有记录键的日表用 `unambiguous` 排除冲突并报告 `excluded_rows`。美股日表用 `view=consensus` 核对 `conflict_fields`。
- 盘前、港美股日线、美股 ETF 日线和全球指数用 `view=quality` 检查 `partition.quality`、`quality_flags` 和冲突排除量。检查 `reference_observed_at`，区分参考值与原值。盘前不得使用 `quality.post_close_references`。

单个归档文件记录 `partition.revision`。用 `partition.refresh` 查变更，`partition.repair` 查修正记录。`classified` 保存 `partition.sources`。`combined` 和 `traded` 没有统一的修订号，保留查询时间、参数和结果。

## 下载和补缺

下列任务默认隐藏，只有用户需要且服务已开放时才调用。服务令牌不能开放隐藏任务。上游密钥 `TUSHARE_TOKEN` 和 `GOLD_API_KEY` 仅在服务端配置。

```sh
finance-mcp news_download 'sources=["cls"]'
finance-mcp market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

只有财联社支持补采历史新闻。行情 `inserted` 表示新增行数。Tushare 从 `day` 当天向前计数。查看 `metadata.error`、`metadata.failures`，只重试可恢复的失败项，再查覆盖情况。

## MCP 调用

默认连接 `/mcp`，按需提供 Bearer 令牌。使用工具列表中的名称，保留 JSON 参数类型。命令 `finance-mcp news_read source=cls limit=5` 对应以下调用。

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

[任务参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)
