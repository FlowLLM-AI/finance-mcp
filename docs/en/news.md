# CLS news

[中文](../zh/news.md)

Run `finance-mcp start` in terminal A as shown in the [quickstart](quickstart.md). Run the commands below in terminal B. Files live in the **server’s workspace**. Local access needs no token by default. For a custom address or authentication, [configure the client](configuration.md) first.

## Get five recent articles

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
```

An empty workspace starts with the last 24 hours. Later downloads look for up to ten recent local IDs, fetch pages of 50 and keep the whole page where they encounter a known ID or reach the oldest reference time. This overlap can catch edits and late arrivals.

The download returns `inserted`, `updated` and `unchanged` counts. Each article in `answer.items` has `news_id`, `published_at`, `modified_at`, `title`, `content` and `url`. A title can be empty. Use `content` for the text.

## Preview or resume

Suppose the file contains A, B and C in that order. C arrived late. Its publication time falls between A and B.

![A preview returns B and C. Reader desk gets A and B on its first call, then C on its next call.](../figure/news-cursor.svg)

```sh
finance-mcp cls_news_read limit=2
finance-mcp cls_news_read consumer=desk limit=2
finance-mcp cls_news_read consumer=desk limit=2
```

| Call | Result with this file | Effect |
| --- | --- | --- |
| Preview | B, C | Newest publication first. Repeat to see the same articles while the file is unchanged |
| First read for `desk` | A, B | Oldest date first, in file order. Saves a position of 2 for this date |
| Next read for `desk` | C | Resumes at the third line. Other readers keep their own positions |

**Reading with a consumer advances its position immediately.** A downstream failure can leave the next call on a different batch. To inspect an earlier article, omit `consumer` and filter by date.

## Refresh a date

```sh
finance-mcp cls_news_download start=2026-12-15 end=2026-12-16
finance-mcp cls_news_read start=2026-12-15 end=2026-12-16 limit=20
```

This selects December 15 in Shanghai. For the last seven calendar days including today, use `days=7` in place of both dates.

- `.finance-mcp/resource/cls_news/YYYYMMDD.jsonl` holds one line per news ID for that day. New IDs append. Revisions replace the original line and older edits are skipped.
- `cursors.json` in the same directory records lines read per consumer and date. Refreshing does not reset positions or replay a revised line already read.
- Publication and modification times come from the source. The file does not record when this machine first saw a story.

See the [bundled CLS notes](../../finance_mcp/builtin/skills/finance-mcp/references/cls_news.md) for a revision example.

[Job reference](tools.md) · [Schedules](configuration.md) · [Documentation](index.md)
