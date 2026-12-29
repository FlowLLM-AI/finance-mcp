# 新闻修订与订阅

[English](../en/news.md)

回测查截止时刻已收到的版本，订阅查上次读取后发生的变化。想知道下一次发布时间，请查[发布日历](calendars.md)。

目录列出已配置的来源、时间精度、上次采集和可能的缺口。两个查询任务共用一份新闻存储。

查询结果为空时，先看 `news_catalog`。某个来源的 `last_success` 为 `null` 表示还没有采集成功的记录。首次采集成功但没有新闻时，`last_success` 会记录时间，`latest` 仍为 `null`。

```sh
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
finance-mcp news_read source=nbs_calendar scheduled_day=2026-12-15
```

`scheduled_day` 仅用于日历来源。传入 `YYYY-MM-DD` 格式的日期，省略 `days`、`start` 和 `end`。时间戳和带时分秒的字符串会被拒绝。

| 我想做什么 | 传什么参数 | 谁记录进度 |
| --- | --- | --- |
| 浏览或回看 | `news_read` 可选 `as_of` | 不改变进度 |
| 连续订阅每次修订 | `news_read_changes consumer=desk` | 每次读完，服务推进这个读者的位置 |
| 处理成功后再确认 | 从 `news_read_changes cursor=""` 开始 | 调用方处理成功后保存 `next_cursor` |

## 怎样核对修订和漏采

记下来源、`news_id`、`published_at` 和 `received_at`。一次更正可能保持相同的 ID 和发布时间，却改变本地接收时间。

如果要动手验证截止时间，运行[回放脚本](replay.md)，再把 `as_of` 调到刚好收到更正的时刻。

[财联社快讯 2563592](https://www.cls.cn/detail/2563592) 的一次记录显示，14:18:26 发布，14:19:12 修改，间隔 46 秒。上游的修改时间不能证明本地何时收到新版。回测时用带时区的 `as_of`，再检查返回版本的 `received_at`。

补采的旧消息会追加到文件末尾。直接读 JSONL 时，先按截止时间筛选，再按 `news_id` 保留最后收到的版本，最后按 `published_at` 排序。标题为空时查看 `content`。需要逐条跟踪修订时保留每一版。

## 采集窗口

需要主动更新时，先在服务启动目录保存 [operations.yaml](../examples/operations.yaml)，只保留 `news_download`。下方命令在本机联网，写入本地工作区。

```sh
finance-mcp run config=operations.yaml news_download 'sources=["cls","fed","nbs","nbs_calendar"]'
```

`news_poll_cron` 每五分钟检查一次。财联社 `cls` 首次取 24 小时，随后每五分钟回看最近 10 个 ID。只有它支持用 `days` 或 `start`、`end` 补历史。其他来源每次读取当前列表，完全没有重叠时标记 `possible_gap`。

- 每 10 分钟取美联储 `fed`、中新网财经 `chinanews`，每 15 分钟取欧洲央行 `ecb`、`coindesk`，每 30 分钟取香港金管局 `hkma`。金管局只提供日期。
- 国家统计局 `nbs` 每小时取一次。轮询 Step 也能访问 `nbs_calendar` 时，在预定发布时间前后 10 分钟内每 5 分钟取一次。`news_calendar_cron` 每天 06:05 更新 `nbs_calendar` 和 `fomc_calendar`。会议取最后一天的美国日历日期。预告不能当成已发布的消息。

## 查历史和订阅变更

```sh
finance-mcp news_read source=cls start=2026-12-15 end=2026-12-16 as_of=2026-12-15T10:10:00+08:00
finance-mcp news_read_changes source=cls consumer=desk limit=2
finance-mcp news_read_changes source=cls 'cursor=""' limit=20
```

普通查询按北京时间的发布日期筛选，起日包含、结束日排除。`days` 按北京时间向前计数，传入 `as_of` 时包含该时间所在的日期，否则包含今天。即使文章在截止时间前已发布，之后才补采到的版本也不可见。每个 ID 只取截止 `as_of` 时本地已收到的最后一版，按发布时间倒序，默认 50 条，最多 2,000 条。仅当该来源在截止时刻前和当时均未收到过记录，才返回 `status: "insufficient_history"`。已有历史但日期范围没有命中时只返回 `{"items": []}`。

![读者 desk 先读 A 和 B，再读 C](../figure/news-cursor.svg)

订阅按收到顺序返回每次修订。使用 `consumer`（1–128 字符）时，每次读到非空批次后立即推进。工作区按来源和读者名分别保存进度，重启后仍可续读。同一来源下使用相同读者名的客户端会共享进度。需要独立阅读时请使用不同的名称。需保证下游处理成功才确认时，传空字符串 `cursor` 开始，处理后自行保存 `next_cursor`。两种方式互斥，均不能与日期、日程过滤或历史截止时间混用。

按北京时间收到日期追加到 `resource/news/<source>/YYYY/YYYYMMDD.jsonl`。`first_seen_at` 表示第一次看到该 ID，`received_at` 表示收到这个版本。`.state/<source>/` 保存抓取进度、读者位置和可从 JSONL 重建的 `index.sqlite3` 索引，`.observations/` 保存每日记录。

[任务参考](tools.md) · [定时配置](configuration.md)
