---
name: finance-mcp
description: 通过 Finance MCP 的 CLI 或 MCP 工具查询财经快讯、发布日历、比特币、大宗商品和 Tushare 数据，检查缺口、补采历史记录或获取实时行情。
---

# 使用 Finance MCP

## 检查服务和权限

优先连接已有服务。先检查 `answer.ready` 和当前账号可用的命令。需要按权限生成中文指南时，再执行第三条命令。

```sh
finance-mcp health_check
finance-mcp help
finance-mcp build_skill language=zh
```

默认服务地址为 `http://127.0.0.1:8080`，自定义地址用 `FLOWLLM_URL`。将 `FLOWLLM_TOKEN` 放在客户端环境中，不要输出凭据。如需本机服务，在工作区父目录运行 `finance-mcp start`。默认定时任务会在启动时联网采集，可能消耗额度。只停止自己启动的实例，在启动目录执行 `finance-mcp daemon stop`。

## 读取已保存的数据

先查对应目录，确认数据源、数据集和标的。按问题替换示例中的日期和标的。先检查 `success`，成功后读取 `answer`。回答时注明来源、时间范围和数据缺口。

### 新闻和发布日历

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=cls as_of=2026-12-15T10:05:00+08:00
```

读取 `answer.items`。回看历史时用带时区的 `as_of`，排除截止时间后才收到的修订。单次查询省略 `consumer` 和 `cursor`。具名 `consumer` 会在读取时推进进度。需要处理后再确认时，用 `'cursor=""'` 开始，处理成功后保存 `answer.next_cursor`。两种订阅方式只能选一种，均需省略日期和截止时间。

### 市场行情

```sh
finance-mcp market_catalog
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16
```

行情在 `answer.rows`。检查覆盖范围时，查看 `answer.complete` 和 `answer.days` 中的缺失时段。新闻和行情可用 `days` 或日期区间，区间包含 `start`，不含 `end`。比特币分钟线按 UTC 日查询，日线按北京时间查询。计算历史收益时排除未收盘的 K 线。

### Tushare

```sh
finance-mcp tushare_catalog
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' limit=5
```

远程校验和读取分区需要鉴权。八位日期用字符串。静态表省略 `partition`，自定义查询用返回的 `day` 作分区键。若 `answer.partition.status` 为 `conflicted`，先报告冲突并暂停合并。另行核对日期、证券代码和单位。

校验和读取时使用相同的 `view`，默认 `raw`。实时分钟用 `combined` 查看补采后的单个窗口，`traded` 查看截至该分钟有过成交的证券。两者都可能包含后来补到的数据。竞价用 `classified` 核对股票与 ETF 归属，检查 `missing` 和 `unclassified`。需要排除冲突键时，有记录键的日表可用 `unambiguous`，报告 `excluded_rows`。美股日表可用 `consensus` 读取一致字段，检查 `conflict_fields`。复牌股的 `quality.post_close_references` 只供盘后核对，不能回填盘前。

盘前表、港美股日线、美股 ETF 日线和全球指数可用 `view=quality`。检查 `partition.quality` 和行级 `quality_flags`，报告冲突排除量。盘前参考前收要核对 `reference_observed_at`，不能当作原值。用 `partition.revision` 定位文件版本，`partition.refresh` 查看变更，`partition.repair` 核对修复记录。判断快照是否完整时，检查 `missing` 和实际的 `trade_time`。

## 下载和补缺

仅在需要更新且有权限时下载或获取实时行情。`TUSHARE_TOKEN` 和 `GOLD_API_KEY` 等上游密钥由服务端配置。

```sh
finance-mcp news_download 'sources=["cls"]'
finance-mcp market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16
finance-mcp market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

新闻只有 `cls` 支持按日期补采。行情的 `inserted` 表示新增行数。Tushare 手动下载从 `day` 当天向前计数，包含当天。失败时查看 `metadata.error` 和 `metadata.failures`，只重试可恢复的失败项，补采后重新检查覆盖范围。

## MCP 调用

默认连接 `/mcp`，按需提供 Bearer 令牌。以工具列表中的名称为准，保留 JSON 参数类型。命令 `finance-mcp news_read source=cls limit=5` 对应以下调用。

```json
{"name":"news_read","arguments":{"source":"cls","limit":5}}
```

[任务参数](https://flowllm-ai.github.io/finance-mcp/docs/zh/tools/) · [数据使用经验](https://flowllm-ai.github.io/finance-mcp/docs/zh/field-notes/)
