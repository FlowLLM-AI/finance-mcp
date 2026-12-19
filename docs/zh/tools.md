# 任务参考

[English](../en/tools.md)

运行 `finance-mcp start` 后，在另一个终端执行 `finance-mcp help`，查看当前身份可用的任务。Tushare 下载与本地分区查询需要鉴权。远程 CLI、HTTP 路径和默认 MCP 工具共用任务名，JSON 请求体只包含任务参数。见[四种接入方式](api.md)。

## 数据任务

| 任务 | 必填 | 可选 | `answer` 返回内容 |
| --- | --- | --- | --- |
| `cls_news_download` | — | `days`、`start`、`end` | 新增 `inserted`、更新 `updated`、未变化 `unchanged` 的条数 |
| `cls_news_read` | — | `days`、`start`、`end`、`consumer`、`limit` | 本地快讯列表 `items` |
| `binance_klines_download` | — | `symbol`、`days`、`start`、`end` | 交易对 `symbol`、周期 `interval`（`1m`）、下载行数 `rows`、写入文件 `files` |

## 参数规则

| 参数 | 取值 | 默认行为和含义 |
| --- | --- | --- |
| `start` 和 `end` | 两个 `YYYY-MM-DD` 日期，`start < end` | 包含起始日，排除结束日。快讯按北京时间，K 线按 UTC |
| `days` | 1 到 3660 的整数，与起止日期二选一 | 快讯按含今天在内的自然日计算，K 线按最近 N × 24 小时计算 |
| `symbol` | 2 到 32 个大写字母或数字 | 默认 `BTCUSDT`，交易对须在数据源中存在 |
| `limit` | 1 到 Python 的 `sys.maxsize` 之间的整数 | 默认最多返回 50 条快讯 |
| `consumer` | 长度为 1 到 128 的名称 | 省略时临时查看，传入时在当前工作区按日期保存这个读者的进度 |

用 JSON 传参时，`days` 和 `limit` 要用整数，例如 `{"days":1,"limit":5}`。`start` 和 `end` 要用日期字符串。

省略范围时，下载任务首次取最近 24 小时，之后增量更新。读取任务会查所有已保存日期，直到达到条数上限。

```sh
finance-mcp cls_news_read limit=5
finance-mcp cls_news_read consumer=desk limit=50
```

空工作区里两次调用的 `answer` 都是 `{"items": []}`。有数据时，第二条命令会推进 `desk` 的阅读进度。详见[快讯的读取顺序](news.md)和 [K 线文件](klines.md)。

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
| HTTP 404 或 MCP 缺少工具 | 确认服务地址、任务名、`enable_serve`、MCP 名单与角色权限 |

用 `finance-mcp help name=cls_news_read` 查看已安装版本的参数定义。[默认配置](../../finance_mcp/builtin/config/default.yaml)还定义了两个可选定时任务。

[配置与调度](configuration.md) · [文档首页](index.md)

## Tushare 历史与实时行情

从仓库根目录安装本地开发版。在服务端环境设置 `TUSHARE_TOKEN` 和私有 `FLOWLLM_TOKEN`。前者只供服务访问数据源，后者用于客户端访问本服务。每个服务进程的限流由 `TUSHARE_RPM` 控制，默认每分钟 180 次。账户权限、积分和每个接口的限额仍由供应商决定。

```sh
python -m pip install .
finance-mcp start workspace_dir="$HOME/market/finance" jobs.tushare_daily_cron.enabled=true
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

- `tushare_catalog` 读取随包提供的[接口目录](../../finance_mcp/tushare/catalog.json)。`docs` 对应 [Tushare 文档](https://tushare.pro/document/2)的页面编号。287 个逻辑名称包含频率变体和 VIP 接口。54 项使用专用规则，其余使用通用参数转发。目录不代表当前账号全部可用。`pro_bar` 需另装 `python -m pip install '.[bar]'`。
- 历史下载的 `day` 是上海日期，`days` 向前计数并包含当日。静态资料只下载一次。实时查询只允许当天。分钟线以日线证券为准，沪深逐代码逐时间点检查，排除北交所。ETF 还需 `etf_basic` 和 `fund_daily`。已完成的小批次可在中断后复用。失败详情见 `metadata.failures`。
- 每个已发布分区保存在 `<workspace_dir>/<resource_dir>/tushare/<dataset>/<partition>/`。`latest.json` 指向按内容摘要命名的 Parquet。静态表传 `static`，按日表传日期，自定义参数查询使用返回的 `day` 作为分区键。`tushare_read` 支持 `columns`、`offset`、`limit`，每次最多 2,000 行。`tushare_coverage` 校验指定文件的完整性。
- [定时配置](../../finance_mcp/builtin/config/default.yaml)默认关闭。`tushare_daily_cron` 在 16:00 和 20:00 刷新基础表和最近七天，`tushare_reference_cron` 在早上单独刷新基础表，`tushare_open_cron` 在 09:26 补涨跌停价，`tushare_minutes_cron` 在盘后补 15 分钟线，`tushare_minute_repair_cron` 在 22:00 补 1 分钟线。`tushare_live_cron` 与 `tushare_etf_cron` 分别发布股票与 ETF 开盘快照和已结束的 15 分钟窗口。盘中采集依赖交易日历和证券基础表，覆盖率低于 80% 时拒绝发布。其他接口可在 cron_steps 中复用 `tushare_download` 并设置 `batch.datasets`、`batch.params`。
- 定时窗口通过 `tushare_read dataset=rt_0945` 等读取，分区为交易日。开盘和分钟窗口分别沿用对应实时接口的授权。
- 自定义分钟查询需指定 `params.ts_code`，可选 `freq`、`start_date` 和 `end_date`。结果单独保存，不覆盖整日分区。
