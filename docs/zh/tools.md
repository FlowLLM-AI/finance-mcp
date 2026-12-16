# 任务参考

[English](../en/tools.md)

运行 `finance-mcp start` 后，在另一个终端执行 `finance-mcp help`，查看当前身份可用的任务。三个数据任务默认都能通过服务调用。远程 CLI、HTTP 路径和默认 MCP 工具共用任务名，JSON 请求体只包含任务参数。见[四种接入方式](api.md)。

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
