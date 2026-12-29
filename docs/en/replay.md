# Replay a headline offline

[中文](../zh/replay.md)

A headline published at 10:00 arrived at 10:03. A correction arrived at 10:09. Could an agent have seen the correction at 10:05? Answer with a real query against two synthetic records. All times use UTC+8.

## Run a local experiment

[Install Finance MCP](quickstart.md) and save the example as `replay.py`. Run `python replay.py`. It uses a temporary workspace and the Python SDK. It needs no service, network or provider key. This fixture writes only the fields the exercise needs. Use [the download job](news.md) for a real archive.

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

## Compare three snapshots

Look for these five lines in the output.

```text
10:02 insufficient_history
10:05 Original
10:10 Correction
20261215:1 Original
20261215:2 Correction
```

![A replay at 10:05 selects the first version](../figure/news-history.svg)

The archive has no receipts at 10:02. At 10:05 it can show the original. At 10:10 the same `news_id` points to the correction. Change `"05"` in the loop to `"09"` to see the correction **at** its receipt time.

The `filtered` assertion checks a different empty result. At 10:05 it asks for articles published on the preceding day. A receipt exists at 10:03 but its publication date falls outside the filter, so `items` is empty without `insufficient_history`.

## Resume after a correction

The last two lines show both versions in receipt order. In a real consumer, save `next_cursor` only after processing the corresponding items successfully. To repeat the first page, pass the empty string again. A [named consumer](news.md) saves its position on the server as soon as the job returns items.

This fixture has no collector state. It tests visibility and cursors, not provider connectivity. See [how the archive works](lifecycle.md) or [diagnose an empty result](troubleshooting.md).
