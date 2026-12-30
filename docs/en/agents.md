# Agent Skill setup

[中文](../zh/agents.md)

## Connect to the service

Test the commands below in the agent’s environment. For a new installation, follow the [quickstart](quickstart.md). To read saved articles without contacting providers, run `finance-mcp run news_read source=cls limit=5` locally. Disabling only the two news schedules leaves the other [schedules](configuration.md#pick-the-smallest-access-scope) active.

By default, the catalog and news examples need no token. Set `FINANCE_MCP_TOKEN` for an authenticated service and `FINANCE_MCP_URL` for a custom address. Manual downloads, live quotes and Tushare partition jobs must be explicitly [published](configuration.md) by the operator.

## Choose CLI or MCP

Try a read-only query in terminal B. Look for saved articles in `items`. An empty list means no articles matched. The reader position stays unchanged.

```sh
finance-mcp health_check
finance-mcp version
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

| Interface | Setup | Test |
| --- | --- | --- |
| CLI | Make `finance-mcp` available in the agent’s environment and set the URL and token if needed | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · Set a Bearer token if required | `news_read` · `{"source":"cls","limit":5}` |

## Install the bundled Skill

Choose the [English](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md) or [Chinese](../../finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) edition. Save just the selected file as `finance-mcp/SKILL.md` in the agent’s skills directory and reload it. Both editions use `name: finance-mcp` and the same CLI commands and MCP arguments. See the [field notes](field-notes.md) for revisions, time zones and coverage.

In Python, `from finance_mcp import load_skill` lets an embedded agent read the Markdown body without the installation header or a running service. Use `load_skill("en")` for English (the default) or `load_skill("zh")` for Chinese. Regional tags such as `en-US` and `zh_CN` also work.

With a pip installation, you can copy the complete Skill, including the header, from the package. Run this script in the agent’s skills directory. Set `language` to `"en"` or `"zh"`. An existing file stops the copy so you can review local changes.

```python
from importlib.resources import files
from pathlib import Path

language = "en"
folder = {"en": "finance-mcp", "zh": "finance-mcp_zh"}[language]
source = files("finance_mcp").joinpath("builtin", "skills", folder, "SKILL.md")
target = Path("finance-mcp/SKILL.md")
target.parent.mkdir(exist_ok=True)
with target.open("xb") as stream:
    stream.write(source.read_bytes())
```

## Ask the agent to verify a headline

In a new session try this read-only prompt.

> Read up to five saved CLS headlines as of 2026-12-15 10:05 UTC+8. Include links, publication times and receipt times. Preserve my reading position. If that date predates the archive, say so.

Inspect the tool call. It should use `news_read` with `source=cls`, `limit=5` and a timezone-aware `as_of`. Each `received_at` must be at or before the cutoff. If the agent claims no news was published, check whether the service actually returned `insufficient_history`. [Run an offline reference case](replay.md).

On a service that explicitly exposes `news_download`, you can separately request an update. Expect a download followed by a snapshot read. The collector may contact external providers.

## Inspect the installed service

Use the live help for the enabled commands and the parameter schema for each query. To read updates without acknowledging them, start with an empty cursor.

```sh
finance-mcp help
finance-mcp help name=news_read_changes
finance-mcp news_read_changes source=cls 'cursor=""' limit=5
```

Persist `next_cursor` after processing. A named `consumer` advances on read. If you started a service here, use `finance-mcp daemon stop` in its launch directory when finished.

[Four interfaces](api.md) · [Service configuration](configuration.md)
