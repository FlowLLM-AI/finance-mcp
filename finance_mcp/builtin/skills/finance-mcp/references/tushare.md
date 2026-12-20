# Tushare 数据使用提醒

## 下载前

- 用 `finance-mcp tushare_catalog` 查逻辑名称、可用参数和实时标记。目录收录了频率变体和 VIP 接口。账号实际权限、限速和可用时间由供应商决定。令牌只放在服务进程环境里。
- 历史数据先取 `trade_cal`、`stock_basic` 和 `namechange`，再补日线、复权因子和涨跌停价。股票分钟线依赖当日 `daily`，ETF 分钟线还需要 `etf_basic` 和 `fund_daily`。缺日线先补日线。
- 下载的 `day` 为上海日期，向前数 `days` 个自然日，包含当天。停牌、休市、尚未更新和下载失败要分开看。按公告日取得的财务数据不要当作期末就已公开。

## 盘中

- 单次实时查询走 `tushare_realtime`。定时窗口单独保存，`rt_k_0930` 是开盘快照，每分钟取刚结束的 1 分钟线。ETF 使用 `rt_etf_k_0930` 等名称。不要拿下午的最新价补早盘窗口。
- 定时采集只在开市日运行。沪深上市证券覆盖率低于 80% 会拒绝发布。已发布窗口仍可能缺个股，先查看 `expected` 和 `coverage`。
- 读取窗口使用交易日作分区，例如 `finance-mcp tushare_read dataset=rt_min_0945 'partition="20261218"' limit=5`。权限沿用对应的开盘或分钟接口。
- 对比日线、分钟线和实时数据时，按各接口的字段说明核对成交量、成交额的单位和价格复权口径。保留原始值，避免跨表直接相加或重复换算。

## 缺口与版本

- 历史分钟线按证券代码和交易日核对沪深证券，不含北交所。含开盘记录的 1、5、15 分钟序列分别要求 241、49 和 17 个时间点。重复记录不能抵消缺失。完整小批次可在中断后继续使用。
- 查看 `metadata.failures` 定位失败项。部分成功时已发布分区仍可用。先按原参数重试，再用 `tushare_coverage` 验证目标文件。冲突分区会返回 `complete=false`，先检查 `partition.status`。
- `conflicted` 表示同一记录键仍有多条原始数据。排查时可向 `tushare_read` 传 `allow_conflicts=true`。先核对冲突，再做聚合或关联。
- 默认目录为 `<workspace_dir>/resource/tushare/<market>/`。静态数据通常用 `static`，自定义参数用响应中的 `day`。重新下载可能产生新版本，需要复现时记录 `revision` 和查询参数。
