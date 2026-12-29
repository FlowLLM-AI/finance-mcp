# Release calendars

[中文](../zh/calendars.md)

To answer “Has the announcement happened yet?”, look up the planned date here, then verify the actual statement in [news](news.md).

By default both calendars refresh at startup and at 06:05 Shanghai time. Use `scheduled_day` on a calendar source only, without `days`, `start` or `end`.

![Scheduled dates and received announcements](../figure/calendar.svg)

## Check a date

Replace the dates with ones covered by your saved calendars.

```sh
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
finance-mcp news_read source=fomc_calendar scheduled_day=2026-12-09
finance-mcp news_read source=nbs limit=5
finance-mcp news_read source=fed limit=5
```

Combine `scheduled_day` with `as_of` to recover an earlier plan. The first selects the event date. The second limits calendar revisions to those already received. This example looks at the next day’s schedule as of 18:00 on December 14 in Shanghai.

```sh
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15 as_of=2026-12-14T18:00:00+08:00
```

The first two queries select planned events. The last two show recent announcements. Match the subject and publication date to the event. If it has fallen out of the latest five, [query the publication range](news.md).

| Calendar | Date meaning | Where to verify |
| --- | --- | --- |
| `nbs_calendar` | Planned time in Shanghai, to the minute | `nbs` polls hourly and every five minutes within ten minutes of a release |
| `fomc_calendar` | Final meeting date in the US, date precision only | Check `fed` separately for a statement. A date gives no decision time |

## If the list is empty

Check `news_catalog` and the last successful update. `scheduled_day` selects the planned date. A normal publication range selects the date of a news item. An empty `items` list alone cannot rule out an event or a change of plan.

[Scheduling](configuration.md)
