# 财联社快讯

[English](../en/news.md)

在终端 A [启动服务](quickstart.md) `finance-mcp start`。以下命令在终端 B 执行，使用**服务端**的工作区。本机默认无需令牌。自定义地址或启用鉴权时，请先[设置客户端环境变量](configuration.md)。

## 查看最新 5 条

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
```

首次下载最近 24 小时的快讯。以后每次取本地最近的最多 10 个 ID 作参考，每页请求 50 条。遇到任一已知 ID 或翻到参考记录中最早的发布时间时，会处理完当前整页再停，这样能一并更新部分修订和迟到的快讯。

下载结果里的 `inserted`、`updated`、`unchanged` 分别是新增、更新、未变化的条数。读取时，`answer.items` 中每条快讯包含 `news_id`、`published_at`、`modified_at`、`title`、`content` 和 `url`。标题可能为空，正文看 `content`。

## 临时查看，还是接着上次读

假设文件按行存了 A、B、C 三条快讯。C 到得晚，发布时间却在 A 和 B 之间。

![普通查询按发布时间返回 B、C。读者 desk 首次按行读到 A、B，下次从 C 继续。](../figure/news-cursor.svg)

```sh
finance-mcp cls_news_read limit=2
finance-mcp cls_news_read consumer=desk limit=2
finance-mcp cls_news_read consumer=desk limit=2
```

| 调用 | 图中的结果 | 进度变化 |
| --- | --- | --- |
| 临时查看 | B、C | 按发布时间从新到旧，文件不变时重复查看结果相同 |
| `desk` 首次读取 | A、B | 从最早日期开始，按文件行号读，记下当天已读 2 行 |
| `desk` 再次读取 | C | 从第 3 行继续，其他读者的进度保持不变 |

**带 `consumer` 读取后，进度立即推进。** 即使下游处理失败，下次也可能读到下一批。要找回之前的文章，可以按日期查询并省略 `consumer`。

## 重新下载指定日期

```sh
finance-mcp cls_news_download start=2026-12-15 end=2026-12-16
finance-mcp cls_news_read start=2026-12-15 end=2026-12-16 limit=20
```

这两条命令只处理北京时间 12 月 15 日。要覆盖含今天在内的最近 7 个自然日，把两个日期参数换成 `days=7`。

- `.finance-mcp/resource/cls_news/YYYYMMDD.jsonl` 中，同一天的每个新闻 ID 占一行。新 ID 追加到末尾，修订稿替换原行，更旧的版本会跳过。
- 同目录的 `cursors.json` 按读者、日期记录已读行数。重新下载会保留阅读进度，已经读过的行即使修订也不会再次推送。
- 发布时间和修改时间来自数据源。文件没有记录本机第一次看到这条快讯的时间。

[内置快讯使用经验](../../finance_mcp/builtin/skills/finance-mcp/references/cls_news.md)里有一条修订实例。

[任务参考](tools.md) · [定时更新](configuration.md) · [文档首页](index.md)
