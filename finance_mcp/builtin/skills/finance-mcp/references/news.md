# 财联社快讯使用提醒

- **发布时间早于本地可见时间。** 定时任务每 5 分钟拉取一次。`published_at` 是发布时间，`first_seen_at` 是首次收到时间，`received_at` 是本版收到时间。
- **历史正文可能已修改。** [这条快讯](https://www.cls.cn/detail/2563592) 14:18:26 发布，14:19:12 修改。回测时不能假设 46 秒前就能看到修订稿。
- **最后一行未必最新。** 回刷会把漏掉的旧消息追加到末尾。按 `published_at` 排序，用 `news_id` 去重。标题为空时读 `content`。
- **读取即消费。** 带 `consumer` 读取后进度立即推进，同一条消息的修订会按收到顺序再次出现。历史回看使用带时区的 `as_of`，不传 `consumer`。

[返回 CLI 用法](../SKILL.md) · [财联社电报](https://www.cls.cn/telegraph)
