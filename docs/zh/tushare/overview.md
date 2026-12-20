# Tushare 数据指南

[English](../../en/tushare/overview.md)

要下载一天 A 股行情，先选 `daily` 和交易日期。换成其他市场时，先换对应的交易日历和证券名单，再请求目标分区。

先取交易日历和股票名单，再下载一天的行情。下载时需要上游权限，读取本地文件无需上游令牌。以下示例适用于当前源码版，13 个 Tushare 定时任务默认开启，缺少 `TUSHARE_TOKEN` 时跳过。

[查 287 个接口](catalog.md) · [看执行时间线](schedule.md) · [工作区目录树](workspace.md) · [版本规则](storage.md)

**升级到 0.2.2**　旧版 Connector 模块已移除。若使用过开发版 Tushare，请改用 `from finance_mcp import Market, Snapshot`，并在新的资源目录重新采集。旧文件不会自动迁移。详见[本地文件与版本](storage.md)。

![55 项专用规则与 232 项通用请求](../../figure/tushare-map.svg)

## 下载并验证第一份日线

按[快速开始](../quickstart.md)从源码安装，在服务进程的环境中设置 `TUSHARE_TOKEN`。可选的 `TUSHARE_BASE_URL` 指向独立的[代理脚本](../../../scripts/tushare_proxy.py)。远程调用另需[服务鉴权](../configuration.md)。把示例日期换成已收盘交易日。

```bash
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

`complete=true` 表示文件通过摘要校验且未标记记录冲突。仍需核对交易日、行数和证券名单。休市、停牌、上游尚未更新和下载失败要分别处理。

## 回测和跨表核对

- 手动下载按上海日期从 `day` 向前数 `days` 个自然日，包含当天。回测股票名单时结合 `trade_cal`、`stock_basic` 和 `namechange` 核对当时的证券与名称。财报按公告日判断可见性，报告期末可能尚未披露。
- 沪深股票分钟线依赖当日 `daily`，ETF 依赖 `fund_daily` 和 `etf_basic`。先补依赖表，再按证券和交易日检查时间点。详见[股票分钟线](stocks.md)和 [ETF](etf.md)。
- 合并日线、分钟线和实时报价前，逐接口核对成交量、成交额的单位和价格复权方式。保留原始值，统一口径后再比较。开盘快照缺失时不能用下午的最新价替代，参见[窗口补缺](realtime.md)。
- 核对 `partition.status`，遇到 `conflicted` 先排查[冲突记录](storage.md)。保存查询参数和 `revision`，以便在版本保留期内复查。

## 按市场选择

[股票](stocks.md) · [ETF](etf.md) · [境内指数](indices.md) · [港股](hk.md) · [美股和全球指数](us-global.md)

盘中使用[实时分钟](realtime.md)。批量运行前先了解[共享额度和保护时段](limits.md)。[组件开发](../data.md)介绍如何配置指数和扩展规则。
