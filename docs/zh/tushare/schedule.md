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

## 盘后只读巡检

可在服务器上用系统 cron 单独安排巡检。下例假定服务器使用北京时间，工作日 22:40 运行，在 20:30 分钟下载和 22:00 日线刷新之后。把 Python、行情根目录和报告目录换成部署机绝对路径。先确认数据盘已挂载。报告目录必须在行情根目录之外，建议只允许维护者读取。

```cron
40 22 * * 1-5 /srv/finance/.finance-mcp/current/bin/python -m finance_mcp.steps.tushare.audit --root /srv/finance/.finance-mcp/workspace/resource/tushare --output /srv/finance/.finance-mcp/workspace/minute-audit
```

[巡检程序](../../../finance_mcp/steps/tushare/audit.py)读取本地交易日历。开市时检查当天和前一个交易日，休市时记录 `closed`。可用同一命令追加 `--day 20170330` 单独复查指定日期，单日复查只更新对应日期的报告。巡检不调用行情接口，不消耗下载额度，不改行情或触发补数。

- 先读 `latest.json` 的执行时间和各日状态，再读 `YYYYMMDD.json` 的 `issues`、分区行数、名单映射与输入版本。每个日期保存最近一次结果。只有所有检查通过且没有提示时才标记 `ok`。
- `incomplete` 退出码为 2。先看交易日历、参考表、未完成下载、版本变化、缺码、重复或缺失时点、价格格式和严格成交量检查。按历史代码规则核对沪深股票与 ETF，每个代码需要 241、49、17 个唯一时点。缺口与金额提示可以同时出现。
- `review` 表示有数值提示。日量按手乘 100，普通量差同时超过 50 股或份和日量的 1% 才提示。逐段对照 1 与 5、1 与 15、5 与 15 分钟，一侧为零或量差同时超过 50 和较大一侧的 1% 时提示。按品种和交易所，至少 20 只当日有成交的证券中，某个 15 分钟时段至少 90% 零量时单列，09:30 除外。
- 金额按 [T29](pitfalls.md) 检查。量额仅一项为零、偏离超过 100 元且超过该根金额 1%、或偏离超过 1 万元均提示，超 100 万元另标。原因可重叠，同一根只记一次金额提示。提示只用于复查，避免从其他频率推算补值。
