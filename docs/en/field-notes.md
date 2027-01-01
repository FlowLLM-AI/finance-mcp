# Interpreting financial data

[中文](../zh/field-notes.md)

Use these examples to check when a record became visible, whether a series is complete and when you can join datasets. See [Agent Skill](agents.md) for commands.

**Investigating Tushare data?** Use the [case guide in Chinese](../zh/tushare/pitfalls.md) for symbol identity, minutes, revisions and publication delays. Search the [catalog](sources.md) by API or case ID, such as `T06` for volume differences.

When reporting a result, include the source, time zone, cutoff and gaps. For example, “CLS, Shanghai time, as of 10:05. The 10:09 correction is excluded.”

## Which news version was visible?

Apply two filters. `start` and `end` select publication dates in Shanghai time. `as_of` caps local receipt time. A correction published inside the window but received after the cutoff is unavailable to the backtest.

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

[Corrections, late arrivals and reader positions](news.md)

## How many minutes make a day?

A Shanghai day spans two UTC files. You need 1,440 unique bars for the day, or 1,441 consecutive closes to compare two prices exactly 24 hours apart. For yesterday’s daily return, compare the two latest closed Shanghai daily bars.

Record `versions` for both files. If a file changed between pages, reread the affected range before joining it.

[Close times, write delays and day boundaries](klines.md)

## Why can a full file still have a gap?

A duplicate minute can replace a missing one without changing the row count. For historical Shanghai and Shenzhen stocks, compare each symbol’s timestamps against its trading session. For a live window, inspect `expected`, `received` and `missing`.

Before joining tables, compare keys, units and effective dates. Two volume columns may count shares and lots respectively. Count missing, duplicate and conflicting records separately and keep the reason for each exclusion.

[Stock minutes](tushare/stocks.md) · [Live window repair](tushare/realtime.md) · [Backtests and joins](tushare/overview.md)

[Contribute a verified observation](../../CONTRIBUTING.md)
