# BTC 行情与覆盖检查

[English](../en/klines.md)

昨天收盘看 `binance_daily`，今天盘中看 `market_realtime`，排查缺口看 `binance_1min`。原油与贵金属另见[商品报价](commodities.md)。

在服务启动目录执行本地下载。远程下载和实时行情需要鉴权。`market_catalog` 返回默认标的、单位、主键、时区和启用状态。指定 `symbols` 时只选一个数据集。

```sh
finance-mcp market_catalog
finance-mcp start job=market_download 'datasets=["binance_1min","binance_daily","wti_daily"]'
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7 'columns=["open_time","close"]'
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
finance-mcp start job=market_realtime dataset=binance_daily 'symbols=["BTCUSDT"]'
```

完整 UTC 日有 1,440 个不同的分钟。比较相隔 24 小时的两个收盘价时，要连两端一起取 1,441 根。其他计价单位见[商品指南](commodities.md)。

## BTC 三种时间范围

- `binance_daily` 独立下载官方北京时间日线。只保存已收盘日线，首次取最近七天。00:05 更新，08:05 和 20:05 重试待补区间。昨日涨跌比较最后两根日线的收盘价。
- `market_realtime` 返回北京时间今天的日线，`closed=false`。盘中涨跌比较现价和今日开盘价，不写入历史文件。
- `binance_1min` 首次取 24 小时，每分钟重叠 5 根。算 24 小时涨跌需 1,441 根连续分钟线。08:10 检查昨日 UTC 分区和缺口，分钟齐全时核对昨日北京时间日线。

![北京时间一天跨两个 UTC 文件](../figure/utc-day.svg)

## 最新一分钟为什么看起来偏早？

[币安 K 线](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)用 `open_time` 标记开盘时间。北京时间 15:57:30 查询时，15:57 这一根还没收盘，最新已收盘的一根标记为 15:56。计算落盘延迟时，用首次写入时间减去 `open_time + 1 分钟`。

以下是两次 BTCUSDT 本地观察，时间均为北京时间。网络和写盘耗时会变化，这两个样本无法保证延迟上限。

| 开盘 | 收盘 | 首次写入 | 收盘后延迟 |
| --- | --- | --- | ---: |
| 15:55:00 | 15:56:00 | 15:56:05.23 | 5.23 秒 |
| 15:56:00 | 15:57:00 | 15:57:00.62 | 0.62 秒 |

日文件会反复改写，文件修改时间无法还原每根线的首次写入时间。每轮重读 5 根已保存的线时，返回 6 根可能只新增 1 根。核对下载结果中的 `rows` 和 `inserted`。北京时间 08:00 切换 UTC 日文件。

## 油价和金银

08:05 和 20:05 更新 `wti_daily`，单位美元/桶。取 DataHub 的 EIA 库欣现货实际报价日。缺报价用 `no_observation` 表示，不能把休市当作价格为零。

金银快照默认开启。设置 `FINANCE_METALS_ENABLED=0` 可同时停用快照和日线。`metals_spot` 按报价时间存 XAU、XAG 快照。`metals_daily` 还需要 `GOLD_API_KEY`，按 UTC 自然日取 OHLC，工作区每小时最多 10 次历史请求，重试也计数。

[免费注册 Gold API](https://gold-api.com/signup)，登录后在 Dashboard → API Keys 创建密钥，设置到服务进程的 `GOLD_API_KEY` 环境变量后重新启动。FlowLLM 0.4.5 起可直接使用 [`.env` 配置](configuration.md)。用 `finance-mcp market_catalog` 查看 `metals_daily.enabled`，再查看实际下载结果。开启状态只能说明配置齐全。[免费历史和 OHLC 共用每小时 10 次请求](https://gold-api.com/faqs)。

黄金和白银在同一个工作区共享滚动 60 分钟上限。每次发出历史请求前先预留一次，网络失败和重试也会计数。启动补采时每个标的最多取 5 天。第 11 次会在本机返回 `gold_hourly_limit`，缺口留待后续补采。快照不占历史额度。其他工作区或应用共用同一个密钥时，请合并计算。计数保存在 `resource/market/.state/metals_daily/requests.json`。

## 存储和查询

在 `resource/market/<dataset>/<symbol>/` 下，日线按 `YYYY.parquet` 保存，分钟和快照按 `YYYY/YYYYMMDD.parquet` 保存。`.state/` 保存摘要和修订，`.pending/` 合并待补区间，`.observations/` 记录每次结果。日线修订前保留最多 6 份旧版本。`rows` 包含重叠行，`inserted` 只数新增。

读取和检查默认取最近有数据的一天。`start` 包含、`end` 排除。读取按时间升序，价格用十进制字符串。`offset` 从 0 开始，`limit` 默认 2,000，最大 10,000。校验按日返回行数、缺口和摘要状态，非连续报价的完整性为 `null`。

[任务参考](tools.md) · [定时配置](configuration.md)
