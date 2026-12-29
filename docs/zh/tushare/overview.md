# Tushare 数据指南

[English](../../en/tushare/overview.md)

先下载一个已收盘交易日的 A 股日线，再按问题选择读取方式。切换市场时，换用当地的交易日历和证券名单。

| 现在要做什么 | 从哪里开始 |
| --- | --- |
| 查已有归档 | 在归档所在机器执行下面的本地检查。只需开放 `tushare_coverage` 和 `tushare_read` |
| 采集第一个交易日 | 配好上游和服务端两种令牌，再运行完整示例 |
| 排查缺少的证券 | 先核对[交易日历和证券名单](stocks.md)，再决定是否重下 |

![55 项专用规则与 231 项通用请求](../../figure/tushare-map.svg)

## 检查已有分区

[安装](../quickstart.md)后，在工作区的父目录保存 [operations.yaml](../../examples/operations.yaml)，只保留 `tushare_coverage` 和 `tushare_read` 两个 Job。把日期换成现有分区。以下命令在本机执行，不启动调度，也无需上游令牌。八位日期需要保留内层双引号，才能按字符串传入。

```sh
finance-mcp run config=operations.yaml tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp run config=operations.yaml tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

先看第一条命令。`complete=false` 且 `partition=null` 时，直接读取这个分区会返回 `not_found`。先核对[资源目录和分区键](workspace.md)。如果只想查询已有数据，可以直接看下方的核验方法。

## 下载并验证第一份日线

按[快速开始](../quickstart.md)安装，在终端 A 启动服务前设置 `TUSHARE_TOKEN`。默认开启 13 个 Tushare 定时任务，未配置上游令牌时跳过采集。读取本地分区无需上游令牌。

直接连接时使用[默认上游](../configuration.md)。如果使用独立[代理脚本](../../../scripts/tushare_proxy.py)，请在代理的独立环境中安装 `httpx python-dotenv starlette uvicorn`。脚本旁的私有 `.env` 填写真正的上游地址，采集端的 `TUSHARE_BASE_URL` 指向代理的 `/tushare` 路由。两端使用相同的 `TUSHARE_TOKEN`。持有该令牌的人都可以通过代理发起上游请求，请限制访问范围，跨网络传输时使用 HTTPS。

要下载并提供远程查询，在 [operations.yaml](../../examples/operations.yaml) 的两个查询 Job 之外再保留 `tushare_download`。两端设置相同的 `FINANCE_MCP_TOKEN`。在终端 A 运行 `finance-mcp start config=operations.yaml`，终端 B 执行下列命令。三处日期使用同一个已收盘交易日。此处的 `extends` 仍会启用默认调度。

```bash
finance-mcp tushare_catalog
finance-mcp tushare_download 'datasets=["trade_cal","stock_basic"]'
finance-mcp tushare_download 'datasets=["daily"]' 'day="20261218"'
finance-mcp tushare_coverage dataset=daily 'partition="20261218"'
finance-mcp tushare_read dataset=daily 'partition="20261218"' 'columns=["ts_code","close"]' limit=5
```

对上面的 `daily` 查询，`complete=true` 表示文件通过摘要校验且未标记记录冲突。仍需核对交易日、行数和证券名单。休市、停牌、上游尚未更新和下载失败要分别处理。

## 留下核验依据

查单个 `daily` 文件时，记录分区键和 `partition.revision`。若读取时修订号变化，重新检查覆盖并读取。记录列和视图。跨文件的 `classified` 查看 `partition.sources`，`combined` 和 `traded` 则需[保存实际返回值](realtime.md)。

- `partition=null` 表示覆盖检查未能定位所需分区。补采前，先查[文件位置与分区键](workspace.md)。
- 原始分区出现冲突时可能无法读取。先核对[冲突键](storage.md)，再选择符合问题的视图，保留被排除记录的说明。

## 该用哪种读取方式？

先用 `tushare_coverage` 查覆盖情况，再用相同的 `dataset`、`partition` 和 `view` 调用 `tushare_read`。前者返回 `complete`，后者返回 `rows`。两者都在 `partition` 中说明本次查询的范围。使用 `--json` 时，这些字段位于 `answer` 下。

| 想知道什么 | `view` | 重点看什么 |
| --- | --- | --- |
| 文件里原本保存了什么？ | `raw`（默认） | 原分区的 `revision`。出现 `status=conflicted` 时默认拒绝读取 |
| [补采后这一分钟齐了吗？](realtime.md) | `combined` | 如 `rt_min_0930`，按代码和行情分钟补缺，检查 `missing` |
| [到这一分钟哪些证券有过成交？](realtime.md) | `traded` | 如 `rt_etf_min_1030`，`first_slot` 是首次观察到正成交量的分钟 |
| [竞价报价属于股票还是 ETF？](storage.md) | `classified` | 用两张竞价表和两份名单分类，核对 `sources`、`conflict_codes`、`unclassified` |
| [日表去掉冲突键后还剩哪些行？](storage.md) | `unambiguous` | 仅适用于声明了记录键的日表。检查 `excluded_rows`，报告被排除的行数 |
| [美股冲突行中哪些值可以用？](storage.md) | `consensus` | 同键逐字段比较，分歧字段留空并列入 `conflict_fields` |
| [盘前缺了哪些字段，报价是否异常？](storage.md) | `quality` | 核对 `quality_flags` 和参考值的可见时间 |

视图只影响本次读取。补采或名单刷新后，再次查询的结果可能变化。回测时保存查询结果，并核对当时已经收到哪些记录。

## 回测和跨表核对

- 手动下载按上海日期从 `day` 向前数 `days` 个自然日，包含当天。回测股票名单时结合 `trade_cal`、`stock_basic` 和 `namechange` 核对当时的证券与名称。财报按公告日判断可见性，报告期末可能尚未披露。
- 沪深股票分钟线依赖当日 `daily`，ETF 依赖 `fund_daily` 和 `etf_basic`。先补依赖表，再按证券和交易日检查时间点。详见[股票分钟线](stocks.md)和 [ETF](etf.md)。
- 合并日线、分钟线和实时报价前，逐接口核对成交量、成交额的单位和价格复权方式。保留原始值，统一口径后再比较。09:30 的缺口只能用对应时点的[分钟记录](realtime.md)补齐。
- 核对 `partition.status`，遇到 `conflicted` 先排查[冲突记录](storage.md)。保存查询参数和 `revision`，以便在版本保留期内复查。

## 按市场选择

[股票](stocks.md) · [ETF](etf.md) · [境内指数](indices.md) · [港股](hk.md) · [美股和全球指数](us-global.md)

盘中使用[实时分钟](realtime.md)。批量运行前先了解[共享额度和保护时段](limits.md)。[组件开发](../data.md)介绍如何配置指数和扩展规则。
