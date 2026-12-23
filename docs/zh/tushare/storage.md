# 本地文件与版本

[English](../../en/tushare/storage.md)

想复现一次计算，先记下数据集、分区和 `revision`。再次比较前确认当时的文件版本还在保留范围内。

文件根目录为 `<workspace_dir>/<resource_dir>/tushare/`。默认资源目录为 `resource`。6 个市场目录和每个接口的具体路径见[接口清单](catalog.md)。

[工作区目录树](workspace.md) · [实时分钟与补缺](realtime.md)

## 按数据找文件

| 数据 | 例子 | 保留规则 |
| --- | --- | --- |
| 名单与按日表 | `a_stock/stock_basic.parquet`、`a_stock/2026/20261218/daily.parquet` | 当前版加最近 6 个不同版本 |
| 海外财务 | `us/us_fina_indicator/AAPL.parquet` | 每只证券 1 版 |
| 历史分钟 | `a_etf/2026/20261218/etf_mins_5min.parquet` | 每日每频率 1 版 |
| 实时分钟 | `a_stock/realtime/20261218/rt_min/0945.parquet` | 原值和补采分别按窗口保存 |

港美股财务文件以原始 `ts_code` 命名。退市的 `00013!.HK` 和后来的 `00013.HK` 属于不同公司，分别保存为 `00013!.HK.parquet` 和 `00013.HK.parquet`。美股代码中的 `!` 也要保留，如 `PVILF!AA`。查询时传原始代码，省略文件扩展名。

## 离线重复记录

普通离线表合并完全相同的行。有记录键的专用表还会逐键比较。只有当另一条原始记录包含一行的全部非空值、且至少多一个值时，才删除较空的那行。不会把两行拼成一行。通用接口没有声明记录键，只做整行去重。历史分钟和实时采集仍执行各自的严格校验。

同一键仍有多行时，原始行保存在同一个 Parquet 文件中。记录按固定顺序排列，避免仅因上游返回顺序改变而新增版本。冲突摘要写入已有的分区信息和观察日志，无需单独的文件。分页失败仍保留旧版。

| 下载结果和分区信息 | 含义 |
| --- | --- |
| `duplicates_removed` | 移除的重复行和已被完整行覆盖的行数 |
| `status=conflicted` | 已保存原始记录，无法保证每个键只有一行 |
| `conflict_keys` | 有冲突的记录键总数 |
| `conflict_codes` | 最多列出前 20 个证券代码，无代码字段时为空 |

冲突分区的 `tushare_coverage` 返回 `complete=false`。默认情况下 `tushare_read` 和 `Market.snapshot()` 都拒绝读取。排查时可显式允许读取原始行。Python 使用 `Market.snapshot(..., allow_conflicts=True)`。直接读取 Parquet 会跳过保护，计算前应先检查分区信息。

```bash
finance-mcp tushare_coverage dataset=us_daily 'partition="20261217"'
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' allow_conflicts=true limit=5
```

## 跨表分类和冲突过滤

`tushare_read` 与 `tushare_coverage` 默认读取原始分区。以下视图在读取时计算，不改写原始记录。

- `view=classified` 同时读取当天的 `stk_auction`、`etf_auction` 和当前的 `stock_basic`、`etf_basic`，需要四张表的权限。按上市日期和可用的退市日期筛选名单。相同报价只保留一次，报价不一致的代码计入 `conflict_codes` 和 `missing`。两张名单都匹配或都不匹配的代码进入 `unclassified`。历史名单可能随整表刷新变化，结果附带四个来源版本。缺少竞价记录不等于零成交。
- `view=unambiguous` 适用于声明了记录键的日表。分页前排除冲突键下的所有行，`excluded_rows` 为排除行数。原分区存在冲突时，覆盖检查仍返回 `complete=false`。

```sh
finance-mcp tushare_read dataset=etf_auction 'partition="20261221"' view=classified limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' view=unambiguous limit=5
```

`tushare_coverage` 传入相同的 `dataset`、`partition` 和 `view`，省略 `limit`。在 `classified` 视图下，`complete` 只检查目标名单。两份名单共有的代码不计入 `expected`，即使 `complete=true` 也要查看 `unclassified`。

## 盘前与价格检查

`tushare_coverage` 自动检查下列完整归档，返回 `partition.quality`。缺少应有记录、发现异常字段或排除冲突行时，`complete=false`。按参数保存的单码查询不参加检查。原始 `tushare_read` 不改列。需要定位到行时使用 `view=quality`，在分页前排除冲突键，给其余行附加 `quality_flags`。异常行保留原值。先看 `flagged` 去重行数，一行可以命中多个原因。

- `stk_premarket` 要求有权读取 `stock_basic`。按上市区间核对 `expected`、`missing`、`unexpected`。只使用有权访问且已发布的停复牌、竞价、09:30 分钟和日线证据。仅有全天停牌标记且没有复牌或成交证据的缺行单列在 `quality.suspended`。复牌、新股及有成交的缺行分别见 `resumed_missing`、`listing_day_missing`、`traded_missing`。缺行不会生成虚拟行情。已有行的前收及涨跌停价若缺失或不是有效正数，标记相应字段名。
- 前收为空时，仅在交易日历所指上个交易日的收盘和当日竞价前收均为正且完全一致时提供 `reference_pre_close`，排除复牌和首日上市。需有 `trade_cal`、`daily` 和 `stk_auction` 的权限与数据。来源版本见 `quality.sources`。参考时间为三者中最晚的版本观测时间。可传带时区的 `reference_as_of` 隐藏此后才可见的参考值。该参数仅限制参考值，名单和其他字段仍按当前归档读取，不能据此还原历史快照。
- `hk_daily`、`hk_daily_adj`、`us_daily`、`us_daily_adj`、`us_etf_daily` 和静态 `index_global` 区分四价不全或非有限值 `incomplete_ohlc`、区间越界 `outside_range`、有量零收盘 `zero_close` 和缺键 `missing_key`。计算收益时，任一端的价格不可用就保留缺值。不要删除中间行后跨日计算。

```sh
finance-mcp tushare_coverage dataset=stk_premarket 'partition="20261223"'
finance-mcp tushare_read dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00 limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261221"' view=quality 'columns=["ts_code","close","quality_flags"]' limit=5
```

上述数据集和 `us_adjfactor` 的整表版本变动时，`partition.refresh` 记录上一版本摘要、增删键数、新增和解除的冲突、唯一同键修订及各字段变动数。每类最多列 20 个键。冲突键消失计删除，不计已解决。相同内容重查保留最近一次变动摘要，查看本次下载的 `changed` 判断是否新发生。首次发布或旧档尚无比较结果时没有该摘要。

## 发布与恢复

校验后原子替换。内容不变不增版，空表不覆盖旧值。自定义查询使用返回的分区键。用 `from finance_mcp import Market, Snapshot` 读取快照。快照只固定版本号，超过保留期限会报错。需要长期复现时另存文件。

`.state` 保存版本摘要、断点和缺口。`.pending` 记录超出两天窗口后仍待补的历史分钟日期。`.observations` 记录批次结果。检查 `metadata.failures` 后重试失败分区。

历史分钟按日期、频率、证券批次和依赖版本复用已通过校验的断点。跨日重试时重新校验分钟网格与需要对照的成交量。成功发布后清理该日期和频率的临时批次。

对按交易日保存的股票和 ETF 历史分钟，`tushare_coverage` 会重新读取该日行情和历史代码规则，核对证券名单、每个应有时点、量价及适用的成交量合计。即使文件摘要正确，缺少必要的日线或名单也不能确认完整。`missing` 包括缺码和校验不通过的代码，`unexpected` 列出名单之外的代码。检查不修改原文件，也不把带查询参数的单只证券结果当成全市场。

在[案例 T21](pitfalls.md)列出的 7 个交易日，15 分钟分区另有 `shanghai_volume_check`。其中 `symbols` 是参与核对的代码数，`source` 和 `revision` 标识用于核对的日线版本。覆盖检查只读，重下前要另存需要保留的历史分钟版本。
