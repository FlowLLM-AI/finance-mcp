# Tushare 执行时间线

[English](../../en/tushare/schedule.md)

分区迟迟没更新时，先选市场和交易日。对照计划请求时间，再查[工作区](workspace.md)里最近一次成功写入的记录。

全部时间为北京时间。图中显示计划请求时点，实际可用时间取决于上游。各市场独立判断交易日。点击任务展开接口列表。

股票和 ETF 的实时行只标出 241 个行情分钟和 15:05 的最终核对。09:00 预检、午休补缺和 15:01–15:04 的补缺不单独画出。详见[实时采集顺序](realtime.md)。

[查看静态时间线](../../figure/tushare-zh.svg) · [定时配置](../../../finance_mcp/plugins/finance/plugin.yaml)

## 如何调整

配置 `TUSHARE_TOKEN` 后按计划采集并使用账号的[共享额度](limits.md)。缺少令牌时自动跳过。首次使用请先确认交易日历与名单已就绪。只关闭股票盘中采集时，将下方内容保存为 `schedule.yaml`。先运行 `finance-mcp config check config=schedule.yaml` 离线核对，再停止当前服务并执行 `finance-mcp start config=schedule.yaml`。其余 18 个定时任务仍会运行。

```yaml
extends:
  - default
schedules:
  tushare_live_cron:
    enabled: false
```

例如，历史分钟线没有更新时，先找 20:30 的下载组，再查下表的 `tushare_minutes_cron` 和它依赖的日线名单。上面的股票实时开关只控制盘中采集。

## 如何读时间表

境内整表、月末权重、申万日线和财务公告每天 10 批。08:00、09:00、09:10 以及 16:00 至 22:00 每小时。A 股休市日第三批为 09:26。盘后日表 7 批，每批从最新日期向前回查。历史分钟单独在 20:30 下载两天。共用凭据的任务共享额度，同一时点可并行。港股 22:00 日表后再刷新财务。

## 21 个下载组对应哪些开关

13 个定时任务默认全部开启。一个任务可以执行多个下载组，同一组也可以在盘前采集、盘后复查。配置中的 cron 表达式给出候选时点，[调度代码](../../../finance_mcp/plugins/finance/data/tushare/collection/schedule.py)再按交易日历和时区筛选。若只启用盘后任务，需确保本地日历和名单已就绪。

| 配置中的 Job | 下载范围 |
| --- | --- |
| `tushare_reference_cron` | 境内整表、月末权重、盘前与盘后观察 |
| `tushare_open_cron` | A 股盘前当日 5 项，另在 08:35、09:05 回查上一交易日的 `margin_detail`，09:15 仅补上一交易日未发布的 ETF 份额 |
| `tushare_auction_cron` | 股票和 ETF 集合竞价 |
| `tushare_daily_cron` | 股票和 ETF 盘后日表，复查盘前与竞价数据 |
| `tushare_minutes_cron` | 股票和 ETF 历史分钟线，各取两个交易日 |
| `tushare_hk_reference_cron` | 港股整表 |
| `tushare_hk_daily_cron` | 港股日表及 22:00 批次末尾的财务 |
| `tushare_us_reference_cron` | 美股整表 |
| `tushare_us_daily_cron` | 美股日表及 15:10 合并补查 |
| `tushare_us_financial_cron` | 美股财务 |
| `tushare_global_cron` | 全球指数 |
| `tushare_live_cron` | 股票最新分钟和补缺 |
| `tushare_etf_cron` | ETF 最新分钟和补缺 |

### 迟到数据与重试

- 境内休市时每天 16:00 仅补查上一交易日尚未发布的 `margin_detail` 和 `etf_share_size`。已有文件不重拉。融资融券需沪、深、北三市齐全，ETF 份额需沪深齐全，证券代码必须唯一。
- `pending` 表示这轮没有发布，`reason` 和 `retry_at` 给出原因和下个计划时点。复权因子首批空表按原计划每五分钟再查，核对已发布的因子代码与当天已有盘前代码。09:25 仍空或缺码就报错。
- ETF 份额要有沪深两市且代码唯一。09:15 只查上个交易日未发布的分区，仍缺时到 16:00 再查。美股原始日线按美东交易日归档。境内开市日早间未发布时，最后一轮安排在 15:10。境内休市日沿用美股收盘后六小时的截止时间。截止后仍空、旧分区重新变空或上游请求失败均报错，不清空旧版。
- 全球指数分页重叠行发生变化时，只丢弃当前代码的本轮分页。等待 2 秒和 4 秒后分别从第一页重试，最多两次，仍受共享额度和盘中保护约束。失败时保留整张旧表。

### 基金名单变化与历史缺码

20:30 的分钟任务先刷新两个交易日，随后首次按 `fund_daily` 回查历史归档。以后 `etf_basic` 新增代码时复查涉及的日期。上市日期可能因基金转换而重置，核对时使用当日日线和历史代码规则。已发布分区补码后，`.pending` 只保留未完成的频率。每次重算缺码，只追加整只通过交易时点和日成交量校验的证券。回补不会改变当时的实时名单或行情。

整份未发布的 ETF 分区在常规刷新和待补任务之后复查，每个交易日最多选 6 个日期与频率组合。从各频率首个已发布年份开始，1 分钟最早到 2010 年，5 和 15 分钟最早到 2009 年，截止到已发布的最后一个交易日，排除本次常规刷新范围、待补任务和已有文件。优先检查未尝试的组合，再按上次尝试时间从早到晚轮转，同一组合至少间隔 7 个自然日。每次请求前至少等待 1 秒，并遵守共享额度和盘中保护。首次发布必须全表通过时间网格和日成交量校验。

已发布 ETF 分区反复补码时，如整批没有进展且失败原因相同，按 1、2、4、7 个自然日逐步延长最短重试间隔，之后保持 7 天。部分成功后只留缺口。每个交易日最多再抽查一个整份缺失的 A 股历史分区，优先历史代码映射，最多请求一页。查看 `history_backfill.stock_samples` 的空表、无效时点或价格、日量差。抽查不发布、不计入补数成功数。

任务元数据和每日巡检中的 `history_backfill` 分别统计历史补数的完成、部分完成和失败数量。查看 `issues` 定位剩余缺码和错误。历史缺口触发巡检复核，常规下载失败仍会让任务失败。收盘任务成功不能证明历史数据已补齐。

独立检查全部基金日线日期可执行以下命令。报告只检查代码覆盖，逐根核验请用盘后巡检。

```sh
python -m finance_mcp.plugins.finance.data.tushare.audit.cli --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit --fund-gaps
```

在 `fund-gaps.json` 中查看各频率缺码、未发布分区、无法核实的日期和当时实时名单之外的成交代码。发现问题时退出码为 2。命令不发请求，也不写补数队列。

## 盘后只读巡检

以下示例假定系统 cron 使用北京时间。若调度器使用其他时区，请先换算执行时间，并用 `python -m finance_mcp.plugins.finance.data.tushare.audit.cli --help` 核对当前安装的参数。

在服务器的系统 cron 中安排[巡检](../../../finance_mcp/plugins/finance/data/tushare/audit/cli.py)，每天北京时间 22:40 运行。周六也要检查美股周五的数据。替换为实际的 Python、行情根目录和报告目录绝对路径。先检查数据盘挂载，报告只允许维护者读取，放在行情根目录之外。巡检只读本地数据，不调用 Tushare、不改行情、不自动补数。

```cron
40 22 * * * /srv/finance/.finance-mcp/current/bin/python -m finance_mcp.plugins.finance.data.tushare.audit.cli --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit --full
```

不带 `--full` 时只查沪深股票和 ETF 历史分钟。加上后，按两地交易日历分别安排以下检查。两边都无需检查时记录 `closed`，一边日历缺失时继续检查另一边。

| 报告 | 检查范围 |
| --- | --- |
| `YYYYMMDD.json` | 境内开市日复查当天和上一交易日的 1、5、15 分钟，共 6 个分区 |
| `premarket/YYYYMMDD.json` | 同两天，结合名单、停复牌、竞价、09:30 和日线检查盘前缺码及无效价格，单列新股与复牌股 |
| `live/YYYYMMDD.json` | 同两天，原始记录优先，补采只填空缺。按采集名单检查每只证券的 241 个时点、时间与窗口、成交额及日量，保留每个文件的金额类型 |
| `hk/YYYYMMDD.json` | 港股交易日复查最近两日的原始、复权日线，区分收盘越界提示和需复核的异常 |
| `us/YYYYMMDD.json` | 北京时间前一天是美股交易日时，回看最近 7 个美股交易日的 `us_daily`、`us_etf_daily`、`us_daily_adj` 和 `us_adjfactor`。按记录键区分数值冲突、仅空值互补和完全重复，保留差异字段和原值，不选取其中一行 |

`live_coverage` 保留原始缺失窗口、原始行数、实际补回行数及剩余缺口。原始 09:30 缺失，但完整名单可由补采核实该时点时，盘前报告以 `recovered_open` 提示。参考仍不算盘前可见。每日 `fund_roster` 按当前基金目录与近 7 个境内交易日的成交记录回看固定名单，按证券和交易日计数，保留当时的名单。港美股 `price_quality` 列出价格告警、跨表冲突和参考数。

先看 `latest.json` 的时间和状态。每次结果保存在 `runs/<run>/`，包括 `summary.json`。同一检查、日期和问题第一次出现计为 `new`，再次发现计为 `ongoing`。同一美股记录键的冲突字段变化见 `added_fields`、`removed_fields`。复查完整且问题消失才计为 `resolved`，检查不完整时保留为 `unverified`。美股冲突记录整条消失时标记为 `us_missing_key`，原冲突保留待核实。日期移出检查范围后，未结报告仍可在 `outstanding.json` 找到。

追加 `--day 20170330` 可复查这一天，带 `--full` 时也查同一日期的美股开市数据。单日复查更新对应日期、归档与未结清单，保留定时任务的 `latest.json`。仅所有检查通过且没有提示时标记 `ok`。

- `incomplete` 退出码为 2。先看交易日历、参考表、未完成下载、版本变化、缺码、重复或缺失时点、价格格式和严格成交量检查。按历史代码规则核对沪深股票与 ETF，每个代码需要 241、49、17 个唯一时点。缺口与金额提示可以同时出现。
- 每日 `--full` 巡检从当天的 `.observations` 提取美股名单和财务刷新结果。`us_refreshes` 列出尚未恢复的失败、沿用的旧行、疑似换码和财年修订。失败标为 `incomplete`，其余发现标为 `review`。单日复查不重放下载日志。
- 金额按 [T29](pitfalls.md#t29-成交额越界可能在汇总后消失) 检查。量额仅一项为零、偏离超过 100 元且超过该根金额 1%、或偏离超过 1 万元均提示，超 100 万元另标。原因可重叠，同一根只记一次金额提示。提示只用于复查，避免从其他频率推算补值。
- `turnover_summary` 列出提示数、占比、证券数和偏离方向。`implied_price` 为成交额除以成交量，零量时为空。能找到同代码日线时，`session_volume_delta` 与 `session_amount_delta` 记录分钟合计减日线值，单位为股或份、元。完整巡检用 `turnover_overlap` 按市场、代码和分钟比较两边的 1 分钟提示，`same_values` 表示高低价、量额四项都相同。任一侧检查不完整时不计算交集。
- `feed_comparison` 对同一代码、同一北京时间的两套 1 分钟数据进行比较，只统计两边都有完整 241 个时点的证券。`different_rows` 按字段统计有差异的分钟数。逐分钟差异不触发改写。全天成交量差超过 0.000001 股或份、成交额差超过 1 分钱时，`feed_daily_totals` 记录历史减实时的差值。巡检期间分区发生变化时，报告会省略受影响的行情对比。
