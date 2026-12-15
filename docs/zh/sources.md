# 回溯历史和增量采集

[English](../en/sources.md)

[数据协议](data.md) · [使用经验](experience.md) · [连接器配置](../../finance_mcp/builtin/config/default.yaml)

以下命令使用[已鉴权的手动采集服务](collection.md)。

## 1. 区分三种进度

| 要回答的问题 | 查看字段 | 说明 |
| --- | --- | --- |
| 实时更新追到哪里 | `anchor` | 只沿连续覆盖区间推进 |
| 历史还缺哪些区间 | `covered`、`gaps` | 历史回补和增量更新分别记录进度 |
| 以前是否已保存这个版本 | `ResourceKey` | 同一来源的修订保留独立版本，重复读取不产生重复副本 |

日期区间包含开始时间，不含结束时间。没有时区的输入按上海时间处理。回补默认跳过已确认的回补区间。要重查修订，请用新请求键并加 `rescan=true`。

## 2. 按日采集

配置好 `TUSHARE_API_TOKEN` 后，`daily` 先查询交易日历 `trade_cal`。确认休市的日期无需数据文件。日历不确定或开市日返回空数据时，会留下缺口。

```sh
finance-mcp collect connector=daily mode=backfill start=2026-12-01 end=2026-12-11 request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
```

上例查询 12 月 1 日至 10 日。每个分区都校验日期、代码唯一性和收盘价。达到行数上限时不确认覆盖。数据按代码排序后计算内容摘要。分区 `daily/20261201` 被修订时，保留原版本并生成新版本。自动采集不含当前未完成的自然日。

## 3. 回补财联社快讯

`cls` 使用 Tushare 新闻接口。60 天是目标范围，实际结果受账号权限和上游响应影响。

```sh
finance-mcp collect connector=cls mode=backfill days=60 request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
finance-mcp collect connector=cls mode=incremental request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
```

达到 1,500 行或收到截断标记时，连接器将时间窗二分重试。若一秒内仍无法取全，则记录该秒缺口。对相同时间的新闻，优先使用来源 ID，缺少 ID 时由来源、时间、标题和正文共同计算标识。没有原生 ID 的修订可能形成新标识。默认向前重叠两小时，较早的迟到或修订可通过回补复查。

## 4. 其他来源

- `btc` 使用 Binance 的 BTCUSDT 小时 K 线。仅记录已结束的时段，缺失的时段记为缺口。
- `gold` 使用 Tushare 的 `sge_daily`。空响应无法单独证明休市，连接器保留该日缺口。

新增来源时，用合成数据测试重复分页、修订、取消、限流和访问失败。上线前另行确认账号权限和真实覆盖范围。
