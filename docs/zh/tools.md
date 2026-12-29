# 任务参考

[English](../en/tools.md)

先按操作选任务。查目录看定义，读取用本地数据，下载会访问上游。失败后先看[下载管理](downloads.md)，再决定是否重试。

用 `finance-mcp help` 查看开放的任务。本地 CLI、远程 CLI、HTTP 和 MCP 都遵守 `expose`。手动下载、实时报价和 Tushare 分区操作都需[显式配置](configuration.md)。

## 按操作选任务

| 操作 | 新闻与日历 | 行情 | Tushare |
| --- | --- | --- | --- |
| 查目录 | `news_catalog` | `market_catalog` | `tushare_catalog` |
| 读本地 | `news_read` / `news_read_changes` | `market_read` | `tushare_read` |
| 下载 | `news_download` | `market_download` | `tushare_download` |
| 实时 | — | `market_realtime` | `tushare_realtime` |
| 查覆盖 | — | `market_coverage` | `tushare_coverage` |

新闻与行情用 `start=2026-12-15 end=2026-12-16` 选 12 月 15 日。Tushare 标准日线下载用 `day="20261215"` 和 `days=1`，读取时用 `partition="20261215"`。复制下方命令时保留数字字符串周围的引号。

![服务权限与数据源权限](../figure/permissions.svg)

## 数据任务

| Job | 必填 | 可选 | 结果 |
| --- | --- | --- | --- |
| `market_catalog` | — | — | 数据集、默认标的、单位和时区 |
| `market_download` | `datasets` | `symbols`, `days`, `start`, `end` | 各标的行数和写入文件 |
| `market_realtime` | `dataset` | `symbols` | 未收盘日线或金银报价 |
| `market_read` | `dataset`, `symbol` | `days`, `start`, `end`, `columns`, `limit`, `offset` | `rows`, `versions` |
| `market_coverage` | `dataset`, `symbol` | `days`, `start`, `end` | `days`, `complete` |
| `news_catalog` | — | — | 来源、精度、回补能力和漏采提示 |
| `news_download` | `sources` | `days`, `start`, `end` | 各来源新增、修订与未变条数 |
| `news_read` | `source` | `days`、`start`、`end`、`limit`、`as_of`、`scheduled_day` | `items`，截止时刻无接收历史时另有 [`status`](replay.md) |
| `news_read_changes` | `source`, `consumer` 与 `cursor` 二选一 | `limit` | `items`, `next_cursor` |

使用 `days`（1–3660）或一组 `YYYY-MM-DD` 日期，包含 `start`，排除 `end`。批次部分失败时查看 `metadata.completed` 和 `metadata.failures`。时区、分页及示例见[新闻](news.md)和[行情](klines.md)。

`news_read` 和 `news_read_changes` 默认返回 50 条，最多 2,000 条。`market_read` 默认返回 2,000 行，最多 10,000 行，`offset` 从 0 开始。分页期间如有定时更新，请对比各页的 `versions`，确认文件版本一致。

## Tushare 历史与实时行情

[请求模型](../../finance_mcp/plugins/finance/steps/tushare/base.py)区分批量请求和单个分区查询。

| 任务 | 必填 | 可选及默认值 |
| --- | --- | --- |
| `tushare_catalog` | 无 | 无 |
| `tushare_download` / `tushare_realtime` | `datasets` 非空列表 | `day`、`days=1`、`params={}`，具体时间范围受数据集约束 |
| `tushare_coverage` | `dataset` | `partition=static`、`view=raw`、`reference_as_of` |
| `tushare_read` | `dataset` | 上述分区字段，以及 `columns`、`offset=0`、`limit=100`、`allow_conflicts=false` |

先按 [Tushare 首次查询](tushare/overview.md)配置上游和服务端令牌，检查账号[权限和限流](tushare/limits.md)。下面的补充示例分别请求多个历史数据集、分钟线和实时行情。仅在开放对应任务后按需执行，调用会消耗额度。

```sh
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic","namechange"]'
finance-mcp tushare_download 'datasets=["daily","adj_factor","stk_limit","index_weight","daily_basic","bak_basic"]' 'day="20261218"' days=7
finance-mcp tushare_download 'datasets=["stk_mins"]' 'day="20261218"'
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

- `tushare_catalog` 读取随包提供的[接口目录](../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml)。`docs` 对应 [Tushare 文档](https://tushare.pro/document/2)的页面编号。286 个逻辑名称包含频率变体和 VIP 接口。55 项使用专用规则，其余使用通用参数转发。目录不代表当前账号全部可用。
- 历史下载的 `day` 是上海日期，`days` 向前计数并包含当日。静态资料只下载一次。实时查询只允许当天。历史分钟线以日线证券为准，沪深逐代码逐时间点检查，排除北交所。ETF 还需 `etf_basic` 和 `fund_daily`。已完成的小批次可在中断后复用。失败详情见 `metadata.failures`。
- [本地文件与版本](tushare/storage.md)按市场、交易日和接口组织。读取用 `static`、日期或返回的 `day`。可指定 `columns`、`offset` 和 `limit`（最多 2,000 行）。
- `days`、`offset` 和 `limit` 使用整数。`allow_conflicts` 使用布尔值 `true` 或 `false`。
- [定时任务](tushare/schedule.md)默认开启。先下载日历和名单。历史分钟在 20:30 取两个交易日，实时任务采集 1 分钟行情。
- `tushare_coverage` 和 `tushare_read` 支持[七种读取方式](tushare/overview.md)。默认 `view=raw`。实时分钟用 `combined` 或 `traded`，竞价用 `classified`，有记录键的日表可用 `unambiguous`。美股按字段取一致值用 `consensus`，盘前或价格核对用 `quality`。只有 `tushare_read` 支持 `allow_conflicts=true`，仅在排查原始冲突行时使用。
- 自定义分钟查询需指定 `params.ts_code`，可选 `freq`、`start_date` 和 `end_date`。结果单独保存，不覆盖整日分区。

### 手动下载历史分钟线

不传 `params` 时，按下表指定整日下载和读取的名称。20:30 的定时任务会同时请求四个下载名称。

| 市场 | `tushare_download` 的 `datasets` 元素 | 校验或读取时的 `dataset` |
| --- | --- | --- |
| 股票 | `stk_mins_1min` | `stk_mins_1min` |
| 股票 | `stk_mins` | `stk_mins_5min` · `stk_mins_15min` |
| ETF | `etf_mins_1min` | `etf_mins_1min` |
| ETF | `etf_mins` | `etf_mins_5min` · `etf_mins_15min` |

## 调用失败时

在 CLI 命令末尾加 `--json` 查看完整响应。先看 `success`，成功后再读 `answer`。任务失败时查看 `metadata.error.code`，重试前先检查 `metadata.error.retryable`。连接失败时请求可能还没到达任务。

| 现象 | 检查方法 |
| --- | --- |
| `invalid_request` | 核对字段名、两个日期是否齐全、是否混用了 `days` 和日期 |
| `provider_http_400` | 数据源拒绝了请求，先核对交易对和日期范围再试 |
| `invalid_kline` | 分钟线的价格、成交量或成交笔数异常，等数据源修正后再补该区间 |
| `invalid_cls_news` | 数据源返回了无效的快讯或时间戳，本批快讯未写入 |
| `provider_busy` 或 `provider_unreachable` | 检查能否连接数据源，稍后用较短的固定日期范围重试 |
| `incomplete_cls_page` 或 `incomplete_klines` | 快讯页或分钟序列不完整，核对数据源是否覆盖所选时段，再重试该区间 |
| HTTP 401 | 服务已启用鉴权，检查 CLI 的 `FINANCE_MCP_TOKEN` 或 HTTP、MCP 的 Bearer Token |
| HTTP 404 或 MCP 缺少工具 | 检查插件选择、任务名、`expose` 和 MCP 前缀 |

查看 `finance-mcp help name=news_read` 和[定时配置](configuration.md)。
