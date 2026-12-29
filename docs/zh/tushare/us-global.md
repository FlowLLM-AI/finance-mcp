# 美股与全球指数

[English](../../en/tushare/us-global.md)

北京时间周六早晨收到的美股数据，先按美国周五交易日查找。全球指数则按各自代码核对最近日期。

## 先确定分区日期

用 `us_tradecal` 确认美东交易日（[T20](pitfalls.md#t20-市场日历和名单分页)）。分别核对 `us_daily` 和 `us_etf_daily`。同一记录键出现不同取值时，查[一致值视图](storage.md)，列出有分歧的字段（[T13](pitfalls.md#t13-同一主键有多个有效版本)）。

美股每日按纽约常规开盘前 5 分钟逐小时倒推 4 批。北京时间为 18:25–21:25 或 19:25–22:25。按 `us_tradecal` 和 XNYS 收盘时间查询，提前收盘时相应提前。常规收盘为次日 04:00 或 05:00，逐小时回看 7 个交易日，至常规收盘后 6 小时。A 股交易日 09:00 后的尾批合并至 15:10。周六早晨仍归档到周五。

每天 15:15 刷新截至前一自然日的美股财务，起始日 20100101。名单不包含 ETF。2026-12-20 代理抽查 `us_etf_basic`，分页返回 6,981 行，单页只返回 6,000 行。

全球指数每 2 小时查 7 个代码的完整历史。A 股交易日跳过 10、12、14 点。各代码按本地最新交易日独立判断更新。

## 校验已有文件

在[已开放查询的服务](overview.md)上执行，按本地存档替换日期。按纽约交易日查询美股。对同一分区分别查原表和一致值视图，检查分歧字段。`index_global` 使用整表键。

```sh
finance-mcp tushare_coverage dataset=us_daily 'partition="20261218"'
finance-mcp tushare_coverage dataset=us_daily 'partition="20261218"' view=consensus
finance-mcp tushare_coverage dataset=index_global
```

`consensus` 的 `partition.disputed_keys` 是有分歧的键数。查看具体分歧列还需要查行。用下方命令读取第一页，核对每行的 `conflict_fields`。折叠过重复行时，`complete` 仍为 `false`。

```sh
finance-mcp tushare_read dataset=us_daily 'partition="20261218"' view=consensus 'columns=["ts_code","close","conflict_fields"]' limit=5
```

## 数据集

| 编号 | API | 用途和条件 |
| --- | --- | --- |
| 02 | [`us_fina_indicator`](https://tushare.pro/document/2?doc_id=393) | 美股财务指标，每天全量刷新，保留上一版，代码来自 us_basic 和已有文件 |
| 04 | [`us_basic`](https://tushare.pro/document/2?doc_id=252) | 美股名单，不限状态，保留同一代码不同上市记录 |
| 05 | [`us_etf_basic`](https://tushare.pro/document/2?doc_id=504) | 美股 ETF 名单，按每页 1,000 行取全量，独立保存，不进入财务下载 |
| 08 | [`us_tradecal`](https://tushare.pro/document/2?doc_id=253) | 美股及美股 ETF 共用的交易日历，核对起止日期和缺日 |
| 14 | [`index_global`](https://tushare.pro/document/2?doc_id=211) | 全球指数日线，按全球列表逐代码取全部历史 |
| 41 | [`us_etf_daily`](https://tushare.pro/document/2?doc_id=506) | 美股 ETF 日线 |
| 42 | [`us_daily`](https://tushare.pro/document/2?doc_id=254) | 美股日线 |
| 43 | [`us_daily_adj`](https://tushare.pro/document/2?doc_id=338) | 美股复权日线 |
| 44 | [`us_adjfactor`](https://tushare.pro/document/2?doc_id=402) | 美股复权因子 |

## 名单重复与日表冲突

`us_basic` 只合并所有字段完全相同的行。同一代码的不同上市记录仍分别保存。2026-12-20 通过代理读取 24,111 行，合并后有 24,110 行。单查 `534425` 也返回两条相同记录。

日表按证券代码和交易日校验，`us_adjfactor` 还包含交易所。下列样本各用一次请求，只查一个代码和一天，上游仍返回两条记录，且 `has_more=false`。

| 数据集 | 代码 | 交易日 | 不一致的字段示例 |
| --- | --- | --- | --- |
| `us_daily` | NVVE | 2026-12-17 | 换手率、总市值 |
| `us_etf_daily` | BUXX | 2026-12-17 | 前收盘价、成交量 |
| `us_daily_adj` | XRPNW | 2026-10-12 | 前收盘价、涨跌额 |
| `us_adjfactor` | AU | 2026-01-05 | 同一交易所的累计复权因子 |

复查时，`XRPNW` 一条记录只缺前收盘价、涨跌额和涨跌幅，其他字段与完整行一致，保留完整行。`NVVE`、`BUXX` 和 `AU` 有非空值冲突，原始行保存在同一文件，分区标记为 `conflicted`。见[冲突处理和读取](storage.md)。不要按行顺序选择价格或复权因子。
