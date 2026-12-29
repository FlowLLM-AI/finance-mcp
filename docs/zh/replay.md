# 离线回放一条快讯

[English](../en/replay.md)

一条快讯 10:00 发布，10:03 收到，10:09 又收到更正。10:05 的 Agent 能看到更正吗？用两条模拟记录做一次真实查询。下文时间均为北京时间。

## 在本机做实验

[安装 Finance MCP](quickstart.md) 后，把示例保存为 `replay.py`，运行 `python replay.py`。实验用 Python SDK 和临时工作区，不启动服务，不联网，也不需要密钥。示例只写入实验需要的字段。真实数据请用[下载任务](news.md)写入。

```python
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from finance_mcp import FinanceMcpApp


async def replay(root):
    stamp = "2026-12-15T10:{}:00.000000+08:00"
    story = dict(source="cls", news_id="demo", kind="news",
                 published_at=stamp.format("00"), first_seen_at=stamp.format("03"))
    path = Path(root) / "resource/news/cls/2026/20261215.jsonl"
    path.parent.mkdir(parents=True)
    with path.open("w", encoding="utf-8") as stream:
        for minute, title in [("03", "Original"), ("09", "Correction")]:
            row = dict(story, received_at=stamp.format(minute), title=title)
            print(json.dumps(row), file=stream)

    async with FinanceMcpApp(workspace={"root": root}) as app:
        for minute in ("02", "05", "10"):
            result = await app.call("news_read", source="cls", as_of=stamp.format(minute))
            assert result.success, result.metadata
            answer = result.answer
            titles = [item["title"] for item in answer["items"]]
            print("10:" + minute, answer.get("status") or (titles[0] if titles else "No match"))

        filtered = await app.call(
            "news_read", source="cls", as_of=stamp.format("05"),
            start="2026-12-14", end="2026-12-15",
        )
        assert filtered.success and filtered.answer == {"items": []}

        cursor = ""
        for _ in range(2):
            result = await app.call("news_read_changes", source="cls", cursor=cursor, limit=1)
            assert result.success, result.metadata
            cursor = result.answer["next_cursor"]
            print(cursor, result.answer["items"][0]["title"])


with TemporaryDirectory() as root:
    asyncio.run(replay(root))
```

## 比较三个时点

在输出里找这五行。

```text
10:02 insufficient_history
10:05 Original
10:10 Correction
20261215:1 Original
20261215:2 Correction
```

![10:05 的回放选中第一版](../figure/news-history.svg)

10:02 时这个来源尚无接收记录。10:05 只能看到原稿。10:10 时，同一个 `news_id` 对应更正稿。把循环中的 `"05"` 改成 `"09"` 再试。**刚好收到时**就能看到更正稿。

脚本还验证了另一种空结果。`filtered` 在 10:05 只查前一天发布的新闻。已有 10:03 的接收记录，但发布日期没有命中，所以 `items` 为空且没有 `insufficient_history`。

## 接着读修订

最后两行按接收顺序列出了两个版本。实际订阅时，处理完这一页再保存 `next_cursor`。想重读第一页，重新传空字符串即可。[具名订阅](news.md)由服务端管理进度，任务返回数据时就会推进游标。

这个临时样本没有采集状态，只能验证版本和游标。下一步可以看[一条数据如何落盘](lifecycle.md)或[排查空结果](troubleshooting.md)。
