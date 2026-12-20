# 本地文件与版本

[English](../../en/tushare/storage.md)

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

## 发布与恢复

校验后原子替换。内容不变不增版，空表不覆盖旧值。自定义查询使用返回的分区键。用 `from finance_mcp import Market, Snapshot` 读取快照，旧导入路径已移除。快照只固定版本号，超过保留期限会报错。需要长期复现时另存文件。

`.state` 保存版本摘要、断点和缺口。`.pending` 记录超出两天窗口后仍待补的历史分钟日期。`.observations` 记录批次结果。检查 `metadata.failures` 后重试失败分区。原有工作区不会自动迁移，使用新的资源目录重新采集。
