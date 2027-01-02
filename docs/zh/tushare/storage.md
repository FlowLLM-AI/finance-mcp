# 本地文件与版本

[English](../../en/tushare/storage.md)

复现计算时保存数据集、分区和 `revision`，回放时同时记录截止时间。

文件根目录为 `<workspace.root>/<workspace.resource_dir>/tushare/`。默认资源目录为 `resource`。6 个市场目录和每个接口的具体路径见[接口清单](catalog.md)。

| 遇到的问题 | 先做哪一步 |
| --- | --- |
| 相同查询得到了不同结果 | 比对 `partition.revision` 和[保留的版本](#按数据找文件) |
| 原始读取因冲突失败 | 核对[重复记录键](#离线重复记录)，记录被排除的行 |
| 下载中断，尚未发布 | 先看[发布与恢复](#发布与恢复)，再重试相同分区 |

## 按数据找文件

| 数据集 | 索引示例 |
| --- | --- |
| 名单与按日表 | `a_stock/stock_basic.json`、`a_stock/2026/20261218/daily.json` |
| 海外财务 | `us/us_fina_indicator/AAPL.json` |
| 历史分钟 | `a_etf/2026/20261218/etf_mins_5min.json` |
| 实时分钟 | `a_stock/realtime/20261218/rt_min/0945.json` |

港美股财务文件以原始 `ts_code` 命名。退市的 `00013!.HK` 和后来的 `00013.HK` 属于不同公司，分别保存为 `00013!.HK.json` 和 `00013.HK.json`。美股代码中的 `!` 也要保留，如 `PVILF!AA`。查询时传原始代码，省略文件扩展名。

每个分区以相邻的 JSON 为发布入口。以日线为例，`daily.json` 中的 `history` 记录发布时间、完整 SHA-256、行数和质量信息。每个摘要只保存一份 `daily.<revision>.parquet`。所有版本长期保留。相同内容复查只更新观察时间，修复证据或冲突状态变化会单独记一条。A → B → A 有三次发布、两份文件。

`as_of` 要求时区，包含截止时刻。每个分区只取截止时已发布的最后一条。尚未发布的日期不返回，某个数据集完全没有可用分区时抛出 `FileNotFoundError`。不传时间时读取最新版本。回补数据按实际可见时间进入历史，交易日期不能证明当时已经收到数据。

```python
from finance_mcp import Market

store = Market("workspace/resource/tushare")
pin = store.snapshot(["daily"], "20261218", "20261218", as_of="2026-12-24T09:30:00+08:00")
print(pin.partitions)
print(pin.table("daily", "20261218", columns=["ts_code", "close"]))
```

## 分钟成交额类型

股票与 ETF 的历史分钟、实时分钟和补采在写入 Parquet 前统一将 `amount` 存为 `Float64`，单位为元。绝对值超过 `2**53` 的整数会在发布前被拒绝，避免精度损失。`Snapshot.table()`、`tushare_read` 和直接读取文件使用相同的已存数据。见 [T32](pitfalls.md#t32-全零窗口的成交额类型)。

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

- `view=classified` 同时读取当天的 `stk_auction`、`etf_auction` 和当前的 `stock_basic`、`etf_basic`，需要四张表的数据。按上市日期和可用的退市日期筛选名单。相同报价只保留一次，报价不一致的代码计入 `conflict_codes` 和 `missing`。两张名单都匹配或都不匹配的代码进入 `unclassified`。历史名单可能随整表刷新变化，结果附带四个来源版本。缺少竞价记录不等于零成交。
- `view=unambiguous` 适用于声明了记录键的日表。分页前排除冲突键下的所有行，`excluded_rows` 为排除行数。原分区存在冲突时，覆盖检查仍返回 `complete=false`。
- `view=consensus` 适用于 `us_daily`、`us_etf_daily`、`us_daily_adj` 和 `us_adjfactor` 的完整交易日分区。按声明的完整记录键分组，复权因子键含交易所。先分组再分页，每个键一行。有值和空值同时出现也算分歧。所有行都空的字段仍为空。分歧字段返回空值并列入 `conflict_fields`。核对 `raw_rows`、`collapsed_rows` 和 `disputed_keys`。缺键时拒绝生成视图，冲突分区仍为 `complete=false`。

```sh
finance-mcp tushare_read dataset=etf_auction 'partition="20261221"' view=classified limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261217"' view=unambiguous limit=5
finance-mcp tushare_read dataset=us_etf_daily 'partition="20261217"' view=consensus 'columns=["ts_code","close","conflict_fields"]' limit=5
```

`tushare_coverage` 传入相同的 `dataset`、`partition` 和 `view`，省略 `limit`。在 `classified` 视图下，`complete` 只检查目标名单。两份名单共有的代码不计入 `expected`，即使 `complete=true` 也要查看 `unclassified`。

## 盘前与价格检查

`tushare_coverage` 自动检查下列完整归档，返回 `partition.quality`。缺少应有记录、发现需要复核的异常字段或排除冲突行时，`complete=false`。按参数保存的单码查询不参加检查。原始 `tushare_read` 不改列。需要定位到行时使用 `view=quality`，在分页前排除冲突键，给其余行附加 `quality_flags`。异常行保留原值。先看 `flagged` 去重行数，一行可以命中多个原因。

- `stk_premarket` 依赖本地的 `stock_basic`。按上市区间核对 `expected`、`missing`、`unexpected`。只使用已发布的停复牌、竞价、09:30 分钟和日线证据。仅有全天停牌标记且没有复牌或成交证据的缺行单列在 `quality.suspended`。复牌、新股及有成交的缺行分别见 `resumed_missing`、`listing_day_missing`、`traded_missing`。缺行不会生成虚拟行情。已有行的前收及涨跌停价若缺失或不是有效正数，标记相应字段名。
- 前收为空时，仅在交易日历所指上个交易日的收盘和当日竞价前收均为正且完全一致时提供 `reference_pre_close`，排除复牌和首日上市。需有 `trade_cal`、`daily` 和 `stk_auction` 的数据。来源版本见 `quality.sources`。参考时间为三者中最晚的版本观测时间。可传带时区的 `reference_as_of` 隐藏此后才可见的参考值。名单和原始字段仍按当前归档读取，不能据此还原历史快照。
- 前收为空时查看 `pre_close_context` 和 `changed_shares`。分类有上市首日、复牌、与前一交易日相比股本变化及未知。股本变化只是同时观察到的现象。缺行的复牌股在竞价和日线前收一致且为正时，才写入独立的 `quality.post_close_references`。核对来源与 `reference_observed_at`。`reference_as_of` 也限制上述参考值与前一交易日股本的使用。原表缺行、空值和覆盖状态保持不变。
- `hk_daily`、`hk_daily_adj`、`us_daily`、`us_daily_adj`、`us_etf_daily` 和静态 `index_global` 区分四价不全或非有限值 `incomplete_ohlc`、区间越界 `outside_range`、有量零收盘 `zero_close` 和缺键 `missing_key`。计算收益时，任一端的价格不可用就保留缺值。不要删除中间行后跨日计算。
- 美股原始日线与同日唯一的 `us_adjfactor.close_price` 均为正且相差超过 0.005 美元时，标记 `cross_table_close`。两张行情表均收零、成交量相同且为正、复权行情和因子表交易所相同、两表因子都为 1，且因子表收盘在 0 与 0.005 美元之间时，单列 `reference_close`。同码多行或对照缺失时不提供参考。保留原始收盘及其告警。
- 港股原始日线仅收盘越界、开盘在有效区间内且 `hk_adjfactor.close_price` 完全相符时，记为 `close_range_advisory`。仍保留 `outside_range`，仅这类提示不会阻止覆盖通过。查看 `quality.advisory` 统计。
- 两类核对都使用同日已发布的本地版本。`quality.sources` 记录版本与观测时间。给 `view=quality` 传带时区的 `reference_as_of` 可隐藏晚于该时间的参考和跨表标记。

```sh
finance-mcp tushare_coverage dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00
finance-mcp tushare_read dataset=stk_premarket 'partition="20261223"' view=quality reference_as_of=2026-12-23T09:25:00+08:00 limit=5
finance-mcp tushare_read dataset=us_daily 'partition="20261231"' view=quality 'columns=["ts_code","close","quality_flags","reference_close","reference_observed_at"]' limit=5
```

上述数据集和 `us_adjfactor` 的整表版本变动时，`partition.refresh` 记录上一版本摘要、增删键数、新增和解除的冲突、唯一同键修订及各字段变动数。每类最多列 20 个键。冲突键消失计删除，不计已解决。相同内容重查保留最近一次变动摘要，查看本次下载的 `changed` 判断是否新发生。首次发布或旧档尚无比较结果时没有该摘要。

## 2020-02-25 基金尾盘核对

[案例 T34](pitfalls.md#t34-交易日内的基金日线可能少了尾盘) 的 `fund_daily` 完整分区可选 `view=quality`，使用日线、`etf_mins` 和 `etf_mins_1min` 数据。仅这次复核的日期启用。按原代码检查本地三频归档，取 2 月 26 至 28 日首条同代码前收。原表和默认读取不变。质量视图有差异时覆盖仍为不完整，`quality.sources` 列出依赖版本。

重放四只补录基金时，先按[尾盘核对表](../../../finance_mcp/plugins/finance/data/tushare/quality/tails.py)逐字段比对当日日线与次日前收。复查原生 1、5、15、30、60 分钟，09:30 单列，以每段末尾时间对齐。三张归档各自核对 14:45 和 15:00 的累计量额与收盘，1 分钟另核对 14:48。`166025.SZ` 原生 5 分钟在这两个端点的累计额均比 1 分钟少 0.01 元。保留各自原值。只在名单缺口中追加通过的整只证券，检查 `repair.previous_revision`、`repair.codes` 和 `volume_exceptions`。

```sh
finance-mcp tushare_coverage dataset=fund_daily 'partition="20200225"' view=quality
finance-mcp tushare_read dataset=fund_daily 'partition="20200225"' view=quality limit=1000 'columns=["ts_code","quality_flags","close","reference_close","reference_vol","reference_amount","reference_observed_at"]'
```

- `daily_volume_short` 与 `daily_close_mismatch` 可同时出现。`cutoff_evidence` 表示 14:48 或 14:49 累计值吻合、可能在 14:49 分钟内截取或未确认。多个时点都吻合时优先显示较早的一个。
- `reference_close` 为 15:00 收盘。`reference_vol` 用 1 分钟合计除以 100，单位为手。`reference_amount` 用 1 分钟金额合计除以 1,000，单位为千元。逐段金额差超过 0.03 元、日合计差超过 0.10 元、截点未确认或存在分钟金额提示时不提供金额。这些数值只适用于此次复核。不要把参考价和原始涨跌字段混算。
- `next_trade_date` 为验证前收的日期。`reference_observed_at` 取所有来源最晚的版本观测时间。带时区的 `reference_as_of` 早于该时间时隐藏参考和差异，返回 `quality.withheld=true`。该视图不能用于恢复盘中可见状态。
- 重放 15 分钟修订时先校验 `repair.intervals.previous_revision`。09:30 单列，上午和下午分开按结束时间汇总。五个周期的逐段量必须相符。仅对量差根使用经两个小周期核准的原生六列，金额单项变动不得扩大与任一小周期的金额差。跳过有金额提示的证券。按留档的 `cells_sha256` 对照逐字段清单，检查旧值、写入原生新值、核对输出摘要和全部 9,690 根的量。保留 T33 的补录信息。

## 发布与恢复

先写入并校验数据，再原子发布 JSON 索引。空表不会覆盖已有内容。自定义查询使用返回的分区键。

`.state` 保存分区锁、断点和缺口。`.pending` 记录超出两天窗口后仍待补的历史分钟日期。`.observations` 记录批次结果。检查 `metadata.failures` 后重试失败分区。

手动和定时全量下载共用发布检查。持有分区锁时，采集器将本次结果与已发布的数据比较。

- A 股和基金日线、股票和 ETF 名单必须包含已发布的证券。美股名单按代码和上市日区分上市记录，允许更名或补录退市日。港美股财务必须保留每个历史报告期。
- 美股新旧名单至少要有一条相同的上市记录。某个代码完全消失时，可以整行沿用缺上市日、已有有效退市日或符合 [T37](pitfalls.md#t37-美股目录中的代码消失) 且有唯一候选代码的记录。原代码被复用或有上市日但无法确定候选时停止发布。`symbol_changes` 只记录疑似换码。
- 美股财务在同一完整报告键下保留不同有效公告日的原始行。核实[财年修订](pitfalls.md#t38-同一报告期的财年标签整体变化)后，用 `fiscal_year_revision` 记录前一版本、期数和年份变化，在 `.state/us_fina_indicator/<symbol>/repairs/` 留存原版本。若公告日也修订，请核对 `fiscal_year_revision.notice_revision` 中的原公告日和新公告日。整期缺失、缺列或已发布的财务历史返回空表时停止发布。
- `retained_keys` 列出本轮沿用的旧记录。读取时按键核对，不能把分区更新时间当作这些记录的更新时间。存在沿用记录时，`tushare_coverage` 返回 `complete=false`。上游重新返回所有记录后清除标记。
- A 股、基金、港股和美股复权因子分别核对同一交易日的旧版。美股还要匹配交易所。因子表与报价表的证券范围可能不同，见 [T17](pitfalls.md#t17-复权因子多于当日报价)。
- A 股和基金日线的开、高、低、收各列，以及上述因子表的复权因子列，都必须有有效数值。个别空值可以保留，缺列或整列无有效数值时拒绝发布。覆盖检查对已发布分区使用相同规则。
- 历史分钟按交易日、频率独立核对已发布的证券，允许经当日行情核实的代码替换。即使日线缺少证券，也不能据此缩减已发布的分钟分区。
- 首次发布没有历史基准，需另行核对覆盖范围。港美股财务仅指定 `ts_code` 时会刷新该证券的完整历史。其他带参数的查询单独保存。

索引发布前中断，读者继续使用上一次提交。重试时核对已有文件的摘要，校验失败就停止。

旧存档使用仓库中的[独立脚本](../../../scripts/migrate_tushare.py)转换。使用独立的空目录，核验记录放在两个目录之外。暂停写入并完成最后一次索引和校验，再同时切换数据和所有读写程序。原目录保留用于回滚。

```bash
python scripts/migrate_tushare.py copy source staging receipts.jsonl
python scripts/migrate_tushare.py index source staging receipts.jsonl
python scripts/migrate_tushare.py verify source staging receipts.jsonl
```

有独立的修复前备份时，给 `index` 和 `verify` 传入相同的 `--backup <目录>`，多个目录可重复指定。脚本核对 `<数据集>/<分区>/info.json` 和 `original.parquet` 的摘要。迁移按成功采集的完成时间建索引，缺少日志时使用分区记录的观察时间。缺乏时间证据的文件标记为 `unverified`，只能按已知摘要定位。日志中版本已丢失时标记为 `unavailable`，命中该时段会报错。

`revision` 标识文件内容，`origin` 记录数据来源。只有 `repair` 对象记录修复证据，可包含 `previous_revision`、`commit`、`codes`、`reconciliation` 和 `intervals`。仅有来源标记不会触发修复归档。

重下已修复的分区时，若数据和类型一致，保留原文件和修复记录，重新计算覆盖情况。后续修订保留历史事件中的修复证据。

历史分钟按日期、频率、证券批次和依赖版本复用已通过校验的断点。重试时重新校验分钟网格和需要对照的成交量，损坏的小批次会重新下载。发布前若日线或 ETF 名单版本已变化，本轮下载报错，保留原有分钟分区。成功发布后清理该日期和频率的临时批次。

对按交易日保存的股票和 ETF 历史分钟，`tushare_coverage` 会重新读取该日行情和历史代码规则，核对证券名单、每个应有时点、量价及适用的成交量合计。即使文件摘要正确，缺少必要的日线或名单也不能确认完整。`missing` 包括缺码和校验不通过的代码，`unexpected` 列出名单之外的代码。检查不修改原文件，也不把带查询参数的单只证券结果当成全市场。

在[案例 T21](pitfalls.md#t21-上海部分-15-分钟线的成交量放大约-100-倍)列出的 7 个交易日，15 分钟分区另有 `shanghai_volume_check`。其中 `symbols` 是参与核对的代码数，`source` 和 `revision` 标识用于核对的日线版本。覆盖检查只读，重下前要另存需要保留的历史分钟版本。

## 重新下载与复现历史分钟线

股票调用 `stk_mins`，ETF 调用 `etf_mins`。下载器分别传入 `freq=1min`、`5min`、`15min`，按原代码和北京时间请求。普通整日下载中，`*_mins_1min` 只取 1 分钟，`*_mins` 会依次取 5 和 15 分钟。只查一种频率时，在隔离环境用客户端请求该频率。上游会修改历史，同一请求在不同日期可能返回不同的值。

### 按原始数据复现一次处理

1. **保存输入。** 以市场、交易日、频率、原始代码和结束时间定位一根行情。保存接口、请求参数及字段、取得时间、响应副本和 SHA-256。另存原 Parquet 及 分区索引、日线和 ETF 名单的版本、代码提交和写文件的依赖版本。记录数据来源和可追溯的起点。仅凭文件摘要无法恢复原值。
2. **确定名单。** 同时保留按日线原码和按[历史代码规则](../../../finance_mcp/plugins/finance/data/tushare/quality/aliases.py)核对的两份结果。股票限沪深，ETF 按当日基金日线和 ETF 名单交集起算。按交易日确认旧代码、份额或后缀变体，向对应分钟接口请求实际交易的代码。保留原行，分别记录新增和移出键。曾在 2010-03-05 前经核实用原生 `600849.SH` 替换错放的 `601607.SH` 行。仅限当次确认的分区，不能批量改名。
3. **逐段验收。** 每个代码需要 241、49、17 个唯一时点。09:30 单列，随后从 09:31、13:01 分别开始，以区间结束时间分组。对照成交量时，日线手数乘 100，与分钟股数或份数比较。分别核对日合计、每个 5 和 15 分钟区间、价格和成交额。量差超过 50 且超过日线折算量的 1% 仅用于筛查。小周期合计用于交叉验证，不能代替原生行情。
4. **按字段重放。** 先在副本中恢复当时的名单补录，再处理已有键的字段修订。[T21](pitfalls.md#t21-上海部分-15-分钟线的成交量放大约-100-倍) 仅替换确认过的 15 分钟 `vol`。按 `ts_code, trade_time` 排序，将这两列与 Float64 的 `vol` 用 Polars 默认 CSV 格式输出，包含表头，按 UTF-8 字节计算 SHA-256，与当时原生 15 分钟记录的同列摘要核对。1、5 分钟逐段汇总和日线也要吻合。价格、成交额、零成交记录和其他证券保持原值。禁止统一除以 100。
5. **核对结果。** 每一步保存输入及输出版本、增删键、逐字段旧值和新值、依据及备份位置。下一步必须接上一步的输出。检查非目标行列不变，重新检查网格和覆盖率。若新下载的值与留档不同，单列为新版本比较。复现旧结果时使用旧输入与已核验的变更明细。缺少旧输入时注明无法精确还原。

例如，2015-06-17 的 `000001.SZ` 在本次核查中，1、5 分钟全天都合计 171,594,225 股，但按 5 分钟分段有 44 段不一致。仅检查日合计会漏掉这个问题。普通下载不会自动执行上述历史修订。

### 复现 2026-12-23 的原生 15 分钟修订

- 在备份中找到与 `repair.previous_revision` 摘要一致的原文件。用当时的请求参数重查，按原代码、时间与留档响应逐值比较。新响应变化时单独报告，重放使用已留档的版本。
- 保留 09:30。其他各段只用有成交的子区间核对首开、最高、最低、末收，整段无成交时用全部子区间。1 分钟和 5 分钟各自汇总后的价格、量、额都要与原生 15 分钟一致。复核日开高低收、15:00 收盘、日量和 [T25 的金额条件](pitfalls.md#t25-三种分钟线成交额相同仍可能与日线有差)。原有正成交变成零的记录暂缓。
- 只按审核清单更新已有键的 `open, high, low, close, vol, amount`，六列取自同一版原生 15 分钟响应。原文件的行序、类型和其他行列不变。金额精度只用于判断，写入时不取整、不补差。
- 本批的 `repair.reconciliation.native_sha256` 按分区计算。将全部入选证券的 17 根记录组成数组，每行依次是原代码、时间字符串和上述六列浮点数。按代码、时间升序排列，用 Python `json.dumps(rows, separators=(",", ":")).encode()` 生成字节后计算 SHA-256。另核对 `batch_sha256`、逐字段变动数和输出文件版本。重新运行覆盖检查，并单列按日线原码直接比较的差异。

### 复现 15:45 的时段和尾盘修订

上述整组六列核对适用于当天早先的批次。对 [T30](pitfalls.md#t30-记录齐全成交却集中到了午后) 和 [T31](pitfalls.md#t31-收盘量漏记与收盘金额多记要分开查) 这 36 个证券日，先看分区的 `repair.reconciliation.scope`，再按保存的逐字段清单重放。

| scope | 日期 | 允许的变化 |
| --- | --- | --- |
| `closing_volume_amount` | 2009-07-02 | 1 只股票，15:00 的 `vol` 和 `amount` |
| `closing_amount_only` | 2013-11-07 | 8 只股票和 1 只 ETF，15:00 的 `amount` |
| `confirmed_intervals` | 2017-03-30 | 26 只股票，241 根的 562 个差异值，小周期有金额提示的区间不改 |

1. 从备份的原分区和元数据开始。逐码核对日线与原生 1、5、15、30、60 分钟。分别检查 1 聚 5、1 聚 15、5 聚 15、15 聚 30 和 15 聚 60 的量额。2009 年的 1 分钟另从接口取证，2013 年的股票 1、5 分钟另有暂存对照。两者均未补发为正式小周期。
2. 逐项验证旧值，再写入同代码、同结束时间、同字段的原生 15 分钟值。2013 年只接受尾根量与四个价格不变、其他根量额不变、改后日量日额严格相同的记录。2017 年另核对小周期汇总价格、日价、日量和整元口径。整元仅用于这次比较，禁止改写分值。
3. 按上一节的数组格式，分别对原生 15 分钟返回值和实际选用的整组记录计算 `native_sha256` 与 `selected_sha256`。2013 年其他时点保留旧价格，两者可以不同。全表检查应仅有 251 根、573 个字段值变化。此次写入使用 pandas 3.0.6 和 PyArrow 25.0.1，写入器版本变化也可能改变文件摘要。
