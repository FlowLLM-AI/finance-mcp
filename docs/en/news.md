# News history and subscriptions

[中文](../zh/news.md)

For a backtest, ask which revision had arrived by the cutoff. For a subscriber, ask which changes have arrived since the last read. Future events belong in [release calendars](calendars.md).

The catalog lists configured sources, precision, last fetch and possible gaps. The two query jobs read the same archive.

Check `news_catalog` before treating an empty response as “no news”. A source with `last_success: null` has no recorded successful collection. A successful empty batch sets `last_success` even when `latest` stays null.

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
```

Use `scheduled_day` only for calendar sources. Supply a `YYYY-MM-DD` date and omit `days`, `start` and `end`. Timestamps and strings containing a time are rejected.

| Goal | Parameter | What happens to the reader position? |
| --- | --- | --- |
| Preview or replay | `news_read` with optional `as_of` | Unchanged |
| Follow revisions automatically | `news_read_changes consumer=desk` | The service advances this reader after each read |
| Confirm processing in another application | Start with `news_read_changes cursor=""` | Save `next_cursor` only after processing succeeds |

## Checking corrections and late arrivals

To check the boundary yourself, [run the replay](replay.md) with `as_of` set to the exact receipt time of the correction.

Record the source, `news_id`, `published_at` and `received_at`. A correction can keep the same ID and publication time but have a different receipt time.

One observation of [CLS item 2563592](https://www.cls.cn/detail/2563592) showed publication at 14:18:26 and an edit at 14:19:12, 46 seconds later. The provider’s edit time cannot tell you when the local archive received that version. For backtests, supply a timezone-aware `as_of` and check the returned `received_at`.

Backfills append older stories to the end of the file. When reading JSONL directly, filter by the receipt cutoff first, keep the last version received for each `news_id`, then sort by `published_at`. Use `content` when the title is empty. Keep every version when tracking revisions.

## Collection windows

For a manual refresh, save [operations.yaml](../examples/operations.yaml) in the launch directory and keep only `news_download`. This command contacts providers and writes to the local workspace.

```sh
finance-mcp run config=operations.yaml news_download 'sources=["cls","fed","nbs","nbs_calendar"]'
```

Every five minutes `news_poll_cron` selects due feeds. CLS (`cls`) starts with 24 hours, then revisits ten recent IDs every five minutes. Only CLS supports historical downloads with `days` or `start` and `end`. Rolling feeds expose the current list. Disjoint lists flag a `possible_gap`.

- Fetch `fed` and `chinanews` every 10 minutes, `ecb` and `coindesk` every 15 minutes and `hkma` every 30 minutes. HKMA supplies dates only.
- Fetch `nbs` hourly. If the polling Step also has access to `nbs_calendar`, fetch every five minutes within ten minutes of a scheduled release. At 06:05 Shanghai time `news_calendar_cron` updates `nbs_calendar` and `fomc_calendar`. Meetings use the final US calendar date. A schedule is a forecast of timing only.

## History and subscriptions

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:10:00+08:00
finance-mcp news_read_changes source=cls consumer=desk limit=2
finance-mcp news_read_changes source=cls 'cursor=""' limit=20
```

Filter by Shanghai publication date, including the start and excluding the end. `days` ends on the Shanghai calendar date of `as_of` when supplied, or today otherwise. A backfilled story published before the cutoff is still excluded if it arrived later. For each ID the last version received by `as_of` wins. Results are newest first, default 50, maximum 2,000. The service returns `status: "insufficient_history"` only when it has no receipt for this source at or before the cutoff. A date range that matches nothing in an existing history returns just `{"items": []}`.

![Reader desk gets A and B, then C](../figure/news-cursor.svg)

Subscriptions return every revision in receipt order. A `consumer` (1–128 characters) advances as soon as a nonempty batch is read. The position is stored per source and name in the workspace and survives a restart. Clients using the same name and source share progress. Choose a separate name for each independent reader. For acknowledgement after processing, start with an empty `cursor` and persist `next_cursor` after success. Choose one mode and omit date, schedule and cutoff filters.

Rows append to `resource/news/<source>/YYYY/YYYYMMDD.jsonl` by Shanghai receipt day. `first_seen_at` belongs to the ID, `received_at` to this version. `.state/<source>/` holds fetch state, reader positions and an `index.sqlite3` lookup index rebuildable from JSONL. Daily collection logs live in `.observations/`.

[Job reference](tools.md) · [Schedules](configuration.md)
