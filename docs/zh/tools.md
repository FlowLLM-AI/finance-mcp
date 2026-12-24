# 任务参考

[English](../en/tools.md)

先按操作选任务。查目录看定义，读取用本地数据，下载会访问上游。失败后先看[下载管理](downloads.md)，再决定是否重试。

用 `finance-mcp help` 查看当前身份的[可用任务](api.md)。远程下载、实时请求和 Tushare 分区查询需鉴权。本地单次执行使用 `finance-mcp run …`。

## 按操作选任务

| 操作 | 新闻与日历 | 行情 | Tushare |
| --- | --- | --- | --- |
| 查目录 | `news_catalog` | `market_catalog` | `tushare_catalog` |
| 读本地 | `news_read` | `market_read` | `tushare_read` |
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
| `news_read` | `source` | `days`, `start`, `end`, `limit`, `as_of`, `scheduled_day`, `consumer`, `cursor` | `items`, `next_cursor` |

使用 `days`（1–3660）或一组 `YYYY-MM-DD` 日期，包含 `start`，排除 `end`。批次部分失败时查看 `metadata.completed` 和 `metadata.failures`。时区、分页及示例见[新闻](news.md)和[行情](klines.md)。

## Tushare 历史与实时行情

从仓库根目录安装本地开发版。在服务端环境设置 `TUSHARE_TOKEN` 和私有 `FLOWLLM_TOKEN`。前者只供服务访问数据源，后者用于客户端访问本服务。同工作区同账号的共享限流由 `TUSHARE_RPM` 控制，默认每分钟 300 次。账户权限、积分和每个接口的限额仍由供应商决定。

```sh
python -m pip install .
finance-mcp start workspace.root="$HOME/market/finance"
```

在另一个终端设置同一服务令牌后调用。示例会实际消耗额度，先看目录再选接口。

```sh
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic","namechange"]'
finance-mcp tushare_download 'datasets=["daily","adj_factor","stk_limit","index_weight","daily_basic","bak_basic"]' 'day="20261218"' days=7
finance-mcp tushare_download 'datasets=["stk_mins"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
finance-mcp tushare_realtime 'datasets=["rt_k"]' 'params={"ts_code":"600000.SH"}'
```

- `tushare_catalog` 读取随包提供的[接口目录](../../finance_mcp/components/tushare/catalog.yaml)。`docs` 对应 [Tushare 文档](https://tushare.pro/document/2)的页面编号。286 个逻辑名称包含频率变体和 VIP 接口。55 项使用专用规则，其余使用通用参数转发。目录不代表当前账号全部可用。
- 历史下载的 `day` 是上海日期，`days` 向前计数并包含当日。静态资料只下载一次。实时查询只允许当天。历史分钟线以日线证券为准，沪深逐代码逐时间点检查，排除北交所。ETF 还需 `etf_basic` 和 `fund_daily`。已完成的小批次可在中断后复用。失败详情见 `metadata.failures`。
- [本地文件与版本](tushare/storage.md)按市场、交易日和接口组织。读取用 `static`、日期或返回的 `day`。可指定 `columns`、`offset` 和 `limit`（最多 2,000 行）。
- 默认配置通过 `presets: [tushare]` 加载 Tushare。自定义 `presets` 会替换默认列表。要同时启用运维功能和 Tushare，请写 `presets: [tushare, operations]`。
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

先看 `success`，成功后再读 `answer`。任务失败时查看 `metadata.error.code`，重试前先检查 `metadata.error.retryable`。连接失败时请求可能还没到达任务。

| 现象 | 检查方法 |
| --- | --- |
| `invalid_request` | 核对字段名、两个日期是否齐全、是否混用了 `days` 和日期 |
| `provider_http_400` | 数据源拒绝了请求，先核对交易对和日期范围再试 |
| `invalid_kline` | 分钟线的价格、成交量或成交笔数异常，等数据源修正后再补该区间 |
| `invalid_cls_news` | 数据源返回了无效的快讯或时间戳，本批快讯未写入 |
| `provider_busy` 或 `provider_unreachable` | 检查能否连接数据源，稍后用较短的固定日期范围重试 |
| `incomplete_cls_page` 或 `incomplete_klines` | 快讯页或分钟序列不完整，核对数据源是否覆盖所选时段，再重试该区间 |
| HTTP 401 | 服务已启用鉴权，检查 CLI 的 `FLOWLLM_TOKEN` 或 HTTP、MCP 的 Bearer Token |
| HTTP 404 或 MCP 缺少工具 | 核对 `/jobs/<任务名>` 路径、任务名、`exposure`、鉴权和角色权限 |

查看 `finance-mcp help name=news_read` 和[定时配置](configuration.md)。

[配置与调度](configuration.md) · [文档首页](index.md)
