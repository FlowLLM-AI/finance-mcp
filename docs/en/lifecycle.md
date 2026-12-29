# How one record reaches an agent

[中文](../zh/lifecycle.md)

Take the two versions in the [offline replay](replay.md). A user wants to know what the agent knew at 10:05. Follow the record through the system, then apply the same checks to prices.

## Discover the source and check access

`news_catalog` reports the feeds configured in the current application. For `cls`, `history=true` means the provider supports historical downloads. Check `last_success` separately. A feed can be listed before its first successful poll.

The [manifest](../../finance_mcp/plugins/finance/plugin.yaml) separates the schedule from the jobs exposed to clients. A normal client can read the archive. The scheduler can save data even when that client cannot call `news_download`. Setting `expose: true` on an enabled job lets **every authorized client** invoke it. For one repair, use a local [operations file](downloads.md).

## Collect and store a version

The [download step](../../finance_mcp/plugins/finance/steps/news/download.py) chooses a provider and a window. The [CLS provider](../../finance_mcp/plugins/finance/providers/news/cls.py) supplies records. The [archive](../../finance_mcp/plugins/finance/data/news/store.py) then compares each `news_id` with its current version.

| Observation | Counter | Archive effect |
| --- | --- | --- |
| New ID at 10:03 | `inserted` | Write the first row, setting both receipt times |
| Identical content | `unchanged` | Keep the existing row |
| Correction at 10:09 | `updated` | Append a version with a new `received_at` and the original `first_seen_at` |

When both versions have `modified_at`, an older upstream edit also counts as unchanged. The archive groups rows by **local receipt day** in `resource/news/cls/YYYY/YYYYMMDD.jsonl`. An index stores the version interval and byte location. Keep the JSONL and [collection and reader state](workspace.md) together.

## Verify the answer

A snapshot includes a version from receipt up to, but excluding, the next receipt. The first version is visible in `[10:03, 10:09)`. The correction wins at 10:09. A change feed reads both in file order. Subscribe with an explicit cursor if replaying a page matters.

To verify replay, call `news_read_changes` twice with the same explicit `cursor`. An unchanged archive gives the same `items` and `next_cursor`. With a named reader the first nonempty result advances its position. Compare [the two subscription modes](news.md).

## Repair a gap without changing history

A download today can add a story published yesterday. Its receipt is still today. No backfill can establish that the archive had it yesterday.

- **News.** Check `possible_gap` and the source's historical support. After a [bounded download](news.md), compare IDs and receipts. The warning alone cannot locate every missing story.
- **BTC.** [Check UTC coverage](klines.md), download the missing interval, then repeat the same coverage query. An open minute is still forming.
- **Tushare.** Check the [partition and view](tushare/storage.md). A later publication can replace the current revision. Record the revision you used.

Continue to [job dispatch and plugin ownership](architecture.md) or [Tushare publication](data.md).
