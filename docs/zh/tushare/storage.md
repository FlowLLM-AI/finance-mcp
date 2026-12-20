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
| 实时分钟 | `a_stock/realtime/20261218/rt_min/0945.parquet` | 快照、原值和补采分别按窗口保存 |

旧版 `snapshot/1min`、`feed/1min` 和 `repair/1min` 下的实时文件在校验值与请求版本一致时仍可读取。新数据写入[工作区目录树](workspace.md)中的接口路径。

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

## 发布与恢复

校验后原子替换。内容不变不增版，空表不覆盖旧值。自定义查询使用返回的分区键。用 `from finance_mcp import Market, Snapshot` 读取快照，旧导入路径已移除。快照只固定版本号，超过保留期限会报错。需要长期复现时另存文件。

`.state` 保存版本摘要、断点和缺口。`.pending` 记录超出两天窗口后仍待补的历史分钟日期。`.observations` 记录批次结果。检查 `metadata.failures` 后重试失败分区。原有工作区不会自动迁移，使用新的资源目录重新采集。
