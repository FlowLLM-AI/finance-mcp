# Interpreting financial data

[中文](../zh/field-notes.md)

Use these examples to check when a record became visible, whether a series is complete and when you can join datasets. See [Agent Skill](agents.md) for commands.

**Investigating Tushare data?** Use the [case guide](tushare/pitfalls.md) for symbol identity, minutes, revisions and publication delays. Search the [catalog](sources.md) by API or case ID, such as `T06` for volume differences.

When reporting a result, include the source, time zone, cutoff and gaps. For example, “CLS, Shanghai time, as of 10:05. The 10:09 correction is excluded.”

## Which news version was visible?

A 10:00 headline was first saved at 10:03. A correction arrived at 10:09. A 10:05 backtest can only see the first version. Filter by a timezone-aware cutoff, then check `received_at`. If the workspace did not retain that history, report the uncertainty.

![Version available by 10:05](../figure/news-history.svg)

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

[Corrections, late arrivals and reader positions](news.md)

## How many minutes make a day?

A Shanghai day spans two UTC files. You need 1,440 unique bars for the day, or 1,441 consecutive closes to compare two prices exactly 24 hours apart. For yesterday’s daily return, compare the two latest closed Shanghai daily bars.

![A Shanghai day across UTC partitions](../figure/utc-day.svg)

[Close times, write delays and day boundaries](klines.md)

## Why can a full file still have a gap?

A duplicate minute can replace a missing one without changing the row count. For historical Shanghai and Shenzhen stocks, compare each symbol’s timestamps against its trading session. For a live window, inspect `expected`, `received` and `missing`.

![Equal counts with different timestamps](../figure/coverage.svg)

[Stock minutes](tushare/stocks.md) · [Live window repair](tushare/realtime.md) · [Backtests and joins](tushare/overview.md)

[Contribute a verified observation](../../CONTRIBUTING.md)
