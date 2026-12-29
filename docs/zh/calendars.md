# 发布日历

[English](../en/calendars.md)

回答“公告发了吗”时，先在日历查预定日期，再从[新闻记录](news.md)核实实际发布的内容。

两份日历默认在启动时和每天北京时间 06:05 刷新。`scheduled_day` 仅适用于日历来源，不能与 `days`、`start` 或 `end` 同传。

![预定日期和实际收到的发布内容](../figure/calendar.svg)

## 查某一天

把示例日期换成已采集的日历覆盖的日期。

```sh
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=fomc_calendar scheduled_day=2026-12-09
finance-mcp news_read source=nbs limit=5
finance-mcp news_read source=fed limit=5
```

核对过去某个时刻的预告时，可以同时传 `scheduled_day` 和 `as_of`。前者选事件日期，后者限制当时已经收到的日历版本。示例按北京时间 12 月 14 日 18:00 回看次日安排。

```sh
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15 as_of=2026-12-14T18:00:00+08:00
```

前两条查预告，后两条查最近的实际公告。按主题和发布日期核对同一事件。如果公告已不在最近 5 条中，改用[发布日期区间查询](news.md)。

| 来源 | 日期含义 | 去哪里核实 |
| --- | --- | --- |
| `nbs_calendar` | 国家统计局预定发布的北京时间，精确到分钟 | `nbs` 平时每小时采集一次，预定时刻前后 10 分钟内每 5 分钟采集一次 |
| `fomc_calendar` | 美联储会议结束的美国当地日期，仅精确到日 | 从 `fed` 查实际声明，不能据会期推断决议时刻 |

## 结果为空时

先查 `news_catalog` 里的最近成功时间。`scheduled_day` 选预定日期，普通新闻的日期范围选发布日期。仅凭空的 `items` 不能断定当天没有事件，也可能遇到改期。

[定时配置](configuration.md)
