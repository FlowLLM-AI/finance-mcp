# 一条数据如何到达 Agent

[English](../en/lifecycle.md)

在[离线回放](replay.md)里，同一条快讯有两个版本。要回答 Agent 在 10:05 知道什么，先跟着这条记录走一遍，再把核对方法用到行情里。

## 找到来源，确认权限

`news_catalog` 返回当前应用配置的来源。`cls` 的 `history=true` 说明上游支持历史下载。采集是否成功要另看 `last_success`。来源刚出现在目录里时，可能一次也没采集过。

[插件清单](../../finance_mcp/plugins/finance/plugin.yaml)分别定义调度和对外开放的任务。普通客户端能读存档。即使客户端不能调用 `news_download`，调度仍可以写入。在已启用的任务上设置 `expose: true` 后，**所有获准访问服务的客户端**都能使用它。只补一次时，优先用本地[运维配置](downloads.md)。

## 采集并保存版本

[下载步骤](../../finance_mcp/plugins/finance/steps/news/download.py)选择来源和窗口，[财联社适配器](../../finance_mcp/plugins/finance/providers/news/cls.py)返回记录。[存档](../../finance_mcp/plugins/finance/data/news/store.py)逐条按 `news_id` 与当前版本比对。

| 观察到的记录 | 计数 | 存档变化 |
| --- | --- | --- |
| 10:03 首次出现 | `inserted` | 写入第一行，两个接收时间相同 |
| 内容完全相同 | `unchanged` | 沿用原记录 |
| 10:09 收到更正 | `updated` | 追加新版本，更新 `received_at`，保留 `first_seen_at` |

两版都有 `modified_at` 时，较旧的上游修订也计入未变化。快讯按**本地接收日**写入 `resource/news/cls/YYYY/YYYYMMDD.jsonl`。索引记录版本的可见区间和字节位置。备份时同时保留 JSONL 和[采集、阅读状态](workspace.md)。

## 核验读到的答案

一版快讯从接收时开始可见，到下一版接收时失效。第一版的区间是 `[10:03, 10:09)`，10:09 起返回更正稿。变更流则按文件顺序读到两版。需要重放同一页时，使用显式游标。

要验证同一版本能否重放，连续两次把相同的显式 `cursor` 传给 `news_read_changes`。在存档不变时应得到相同的 `items` 和 `next_cursor`。换成具名读者后，第一次非空读取就会推进进度。详见[两种订阅方式](news.md)。

## 补数据后保留时间边界

今天补到昨天发布的快讯，接收时间仍是今天。补采无法证明昨天的存档里已经有它。

- **快讯。** 查 `possible_gap` 和历史下载能力。[限定窗口补采](news.md)后，比对 ID 和接收时间。缺口提示无法定位每条遗漏的快讯。
- **BTC。** [按 UTC 核对覆盖](klines.md)，补齐缺口，再用相同查询复查。尚未收盘的分钟仍会变化。
- **Tushare。** 核对[分区和视图](tushare/storage.md)。后续发布可能切换当前修订，保留使用过的修订号。

接着看[应用调度和插件分工](architecture.md)或 [Tushare 发布过程](data.md)。
