# Tushare 执行时间线

[English](../../en/tushare/schedule.md)

分区迟迟没更新时，先选市场和交易日。对照计划请求时间，再查[工作区](workspace.md)里最近一次成功写入的记录。

全部时间为北京时间。图中显示计划请求时点，实际可用时间取决于上游。各市场独立判断交易日。点击任务展开接口列表。

股票和 ETF 的实时行只标出 241 个行情分钟和 15:05 的最终核对。09:00 预检、午休补缺和 15:01–15:04 的补缺不单独画出。详见[实时采集顺序](realtime.md)。

[查看静态时间线](../../figure/tushare-zh.svg) · [定时配置](../../../finance_mcp/builtin/config/tushare.yaml) · [共享额度](limits.md)

## 如何调整

配置 `TUSHARE_TOKEN` 后按计划采集并使用账号额度。缺少令牌时自动跳过。首次使用请先确认交易日历与名单已就绪。把下面的配置合并到工作区配置并重启，可单独关闭股票盘中任务。

```yaml
jobs:
  tushare_live_cron:
    enabled: false
```

## 如何读时间表

境内整表、月末权重、申万日线和财务公告每天 10 批。08:00、09:00、09:10 以及 16:00 至 22:00 每小时。A 股休市日第三批为 09:26。盘后日表 7 批，每批从最新日期向前回查。历史分钟单独在 20:30 下载两天。共用凭据的任务共享额度，同一时点可并行。港股 22:00 日表后再刷新财务。

## 20 个下载组对应哪些开关

13 个定时任务默认全部开启。一个任务可以执行多个下载组，同一组也可以在盘前采集、盘后复查。配置中的 cron 表达式给出候选时点，[调度代码](../../../finance_mcp/steps/tushare/schedule.py)再按交易日历和时区筛选。若只启用盘后任务，需确保本地日历和名单已就绪。

| 配置中的 Job | 下载范围 |
| --- | --- |
| `tushare_reference_cron` | 境内整表、月末权重、盘前与盘后观察 |
| `tushare_open_cron` | A 股盘前当日 5 项，另在 08:35、09:05 回查上一交易日的 `margin_detail` |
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
