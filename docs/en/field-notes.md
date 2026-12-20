# Data pitfalls and the bundled Skill

[中文](../zh/field-notes.md)

Give an agent both the commands and the rules for interpreting their results. The [bundled Skill](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md) links to three field notes under `references/`. Keep that directory when installing it.

## Which news version was visible?

A 10:00 headline was first saved at 10:03. A correction arrived at 10:09. A 10:05 backtest can only see the first version. Filter by a timezone-aware cutoff, then check `received_at`. If the workspace did not retain that history, report the uncertainty.

![Version available by 10:05](../figure/news-history.svg)

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:05:00+08:00
```

[News field note](../../finance_mcp/builtin/skills/finance-mcp/references/news.md) · [Read without moving a cursor](news.md)

## How many minutes make a day?

A Shanghai day spans two UTC files. You need 1,440 unique bars for the day, or 1,441 consecutive closes to compare two prices exactly 24 hours apart. For yesterday’s daily return, compare the two latest closed Shanghai daily bars.

![A Shanghai day across UTC partitions](../figure/utc-day.svg)

[Market field note](../../finance_mcp/builtin/skills/finance-mcp/references/market.md) · [BTC guide](klines.md)

## Why can a full file still have a gap?

A duplicate minute can replace a missing one without changing the row count. For historical Shanghai and Shenzhen stocks, compare each symbol’s timestamps against its trading session. For a live window, inspect `expected`, `coverage` and `missing`.

![Equal counts with different timestamps](../figure/coverage.svg)

[Tushare field note](../../finance_mcp/builtin/skills/finance-mcp/references/tushare.md) · [Repair real-time windows](tushare/realtime.md)

## Keep knowledge and permissions separate

Install the [whole Skill directory](../../finance_mcp/builtin/skills/finance-mcp/) to preserve the notes. Generate a [role-specific command guide](agents.md) separately. The service enforces access on each call. You can also [contribute one verified observation](../../CONTRIBUTING.md).
