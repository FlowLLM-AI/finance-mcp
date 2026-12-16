# Quickstart

[中文](../zh/quickstart.md)

Open two terminals on Linux or macOS and use the same Python 3.11+ environment in both. **For your first run, copy just the first code block in each step.** The default example reads local files without contacting a provider.

## 1. Install Finance MCP

<!-- example setup -->

```sh
python -m pip install -U "finance-mcp>=0.2.0"
```

Choose one of these alternatives if needed.

| Goal | Install command | What changes |
| --- | --- | --- |
| Create a virtual environment | `python3 -m venv .venv && source .venv/bin/activate && python -m pip install -U "finance-mcp>=0.2.0"` | Run `source .venv/bin/activate` from the same directory in terminal B too |
| Use uv | `uv pip install -U "finance-mcp>=0.2.0"` | Use your active virtual environment |
| Install from GitHub | `git clone https://github.com/FlowLLM-AI/finance-mcp.git && cd finance-mcp && pip install -e .` | With `-e`, restart the service to pick up Python source changes |
| Install a copy from the repository root | `pip install .` | Reinstall after changing the source |
| Develop and test from the repository root | `pip install -e '.[dev]'` | Includes testing, type checking and formatting tools |

## 2. Start the service in terminal A and leave it running

<!-- example start -->

```sh
finance-mcp start
```

The default address is `http://127.0.0.1:8080`. Local calls need no token. Finance MCP stores data under `.finance-mcp/resource/` in the launch directory. Automatic downloads are off by default. Skip to [step 3](#3-read-saved-news-in-terminal-b) to try a local read.

### Change the address, workspace or token

Pick one row. Start the service in terminal A, then run the matching command in terminal B. To reuse a port or workspace, press `Ctrl+C` in terminal A to stop the previous service first.

| Goal | Terminal A · Start | Terminal B · Call |
| --- | --- | --- |
| Set the default address explicitly | `finance-mcp start service.host=127.0.0.1 service.port=8080` | `finance-mcp cls_news_read limit=5` |
| Use another port if 8080 is busy | `finance-mcp start service.port=8090` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp cls_news_read limit=5` |
| Run a second instance alongside the first | `finance-mcp start workspace_dir=.news2 service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp cls_news_read limit=5` |
| Set several fields with a JSON object | `finance-mcp start 'service={"host":"127.0.0.1","port":8090}'` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp cls_news_read limit=5` |
| Require a token | `FLOWLLM_TOKEN='<token>' finance-mcp start` | `FLOWLLM_TOKEN='<token>' finance-mcp cls_news_read limit=5` |
| Choose a different server token variable | `NEWS_TOKEN='<token>' finance-mcp start service.token_env=NEWS_TOKEN` | `FLOWLLM_TOKEN='<token>' finance-mcp cls_news_read limit=5` |

Set `FLOWLLM_URL` to the service root without `/cls_news_read` or `/mcp`. A variable before a command applies only to that call. To keep using port 8090, run `export FLOWLLM_URL=http://127.0.0.1:8090` in terminal B. Run `unset FLOWLLM_URL` to restore the default.

For the token examples, run `openssl rand -hex 32` once and replace both `<token>` placeholders with the same value. The last row changes the variable name on the server only. The client still reads `FLOWLLM_TOKEN`. Access from another machine requires authentication. See [deployment and authentication](configuration.md).

<details>
<summary>Combine a custom port, a separate workspace and authentication</summary>

Start the service in its own workspace in terminal A.

```sh
FLOWLLM_TOKEN='<token>' finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.news2
```

Use the same token in terminal B. Both the CLI and HTTP calls read up to five articles from `.news2`.

```sh
export FLOWLLM_URL=http://127.0.0.1:8090
export FLOWLLM_TOKEN='<token>'
finance-mcp cls_news_read limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"limit":5}' "$FLOWLLM_URL/cls_news_read"
```

For MCP, connect to `http://127.0.0.1:8090/mcp` with the same Bearer token and call `cls_news_read` with `{"limit":5}`. The Python MCP example in step 3 reads the environment variables above.

When finished, run `finance-mcp daemon stop workspace_dir=.news2` in the launch directory and `unset FLOWLLM_URL FLOWLLM_TOKEN` in terminal B.

</details>

### Control access to data jobs

| Goal | Terminal A · Start | Result |
| --- | --- | --- |
| Publish only `cls_news_read` across all remote interfaces | `finance-mcp start 'service.jobs=["cls_news_read"]'` | CLI, HTTP and MCP can only call `cls_news_read` |
| Limit the MCP tool list | `finance-mcp start 'service.mcp.jobs=["cls_news_read"]'` | MCP lists only `cls_news_read`. CLI and HTTP can still call `cls_news_download` |
| Change the MCP path | `finance-mcp start service.mcp.path=/tools` | Connect your MCP client to `http://127.0.0.1:8080/tools` |
| Prefix MCP tool names | `finance-mcp start service.mcp.prefix=news_` | Call `news_cls_news_read` in MCP and `cls_news_read` in CLI and HTTP |
| Disable MCP | `finance-mcp start service.mcp.enabled=false` | CLI and HTTP can still call `cls_news_read` |

<details>
<summary>Save settings in YAML and override the port on the command line</summary>

Save the following as `app.yaml`. Run both terminals from the directory containing that file.

```yaml
workspace_dir: .news2
service:
  port: 8090
  mcp:
    prefix: news_
    jobs: [cls_news_read]
```

| Goal | Terminal A · Start | Terminal B · Call |
| --- | --- | --- |
| Share one configuration file | `finance-mcp start config=app.yaml` | `finance-mcp cls_news_read config=app.yaml limit=5` |
| Override the port for one run | `finance-mcp start config=app.yaml service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp cls_news_read config=app.yaml limit=5` |

At startup, command-line options override YAML settings. For client calls, `FLOWLLM_URL` overrides the address in the file. Run `finance-mcp daemon stop config=app.yaml` to stop the service in this workspace. [More configuration options](configuration.md)

</details>

<details>
<summary>Enable scheduled downloads</summary>

These commands contact providers at startup. Skip them for a local read. Each scheduled run waits a random 0 to 5 seconds before requesting data.

| Goal | Terminal A · Start | Frequency after startup |
| --- | --- | --- |
| Update CLS news only | `finance-mcp start jobs.cls_news_cron.enabled=true` | Every five minutes |
| Update BTCUSDT candles only | `finance-mcp start jobs.binance_klines_cron.enabled=true` | Every minute |
| Update both datasets | `finance-mcp start jobs.cls_news_cron.enabled=true jobs.binance_klines_cron.enabled=true` | Each job keeps its own schedule |

</details>

## 3. Read saved news in terminal B

<!-- example run -->

```sh
finance-mcp cls_news_read limit=5
```

This reads up to five saved articles. In a new workspace, `answer.items` is `[]`. Omit `consumer` to preview articles newest first without changing your position. With `consumer`, the reader starts with the oldest day that has unread articles, reads in file order and saves its position for each day.

| Goal | Command | Result |
| --- | --- | --- |
| Use the defaults | `finance-mcp cls_news_read` | Up to 50 recent articles across all saved dates |
| Check today | `finance-mcp cls_news_read days=1 limit=5` | Up to five articles from today in Shanghai time |
| Select a date range | `finance-mcp cls_news_read start=2026-01-01 end=2026-01-03 limit=10` | Up to ten articles from January 1 and 2 in Shanghai time |
| Resume reading | `finance-mcp cls_news_read consumer=desk limit=5` | Run again to continue from the last saved position |
| Limit a reader to selected dates | `finance-mcp cls_news_read consumer=desk days=2 limit=5` | Advances `desk` only for yesterday and today |
| Use another reader | `finance-mcp cls_news_read 'consumer=News Team' limit=5` | Quote names with spaces. Each reader has independent positions |
| Export a query | `finance-mcp cls_news_read limit=5 --output news.json` | The client saves the object containing `items` to disk. The `answer` field contains `news.json` |
| Run once without a service | `finance-mcp start job=cls_news_read limit=5` | Reads the default workspace in the current directory and exits |
| Export from a local workspace | `finance-mcp start job=cls_news_read workspace_dir=.news2 limit=5 --output news.json` | Reads from `.news2` and writes `news.json` |

Use a positive integer for `limit`. Choose `days` from 1 to 3660 including today, or provide both `start` and `end`. The range includes the start date and excludes the end date. The two forms are mutually exclusive. A `consumer` name can have 1 to 128 characters. See [reading order and cursors](news.md) and the [job reference](tools.md).

<details>
<summary>See the abbreviated response for an empty workspace</summary>

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "cls_news_read" }
}
```

</details>

### Four ways to call the app

All four examples read up to five saved articles without advancing a cursor. CLI and HTTP return the full JSON response with articles in `answer.items`. The MCP and Python SDK examples print `answer`, which looks like `{'items': []}` in a new workspace.

These examples use the defaults from step 2. CLI, HTTP and MCP connect to the service in terminal A.

#### CLI

```sh
finance-mcp cls_news_read limit=5
```

#### HTTP

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

#### MCP

Call `cls_news_read` over Streamable HTTP. In an existing MCP client, pass `{"limit":5}` as the tool arguments.

```python
import asyncio
import os
from fastmcp import Client

async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        result = await client.call_tool("cls_news_read", {"limit": 5})
        print(result.structured_content["answer"])

asyncio.run(main())
```

#### Python SDK

Call the app in process without a server or token. Run from the server’s launch directory to read the same `.finance-mcp/` workspace.

```python
import asyncio
from finance_mcp import FinanceMcpApp

async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("cls_news_read", limit=5)
        print(result.answer)

asyncio.run(main())
```

[API details and more examples](api.md) · [Startup options and authentication](configuration.md)

### Download news and minute candles

These commands contact the providers. Choose one in terminal B. After a news download, run `finance-mcp cls_news_read limit=5` to see the articles.

| Goal | Command | Range |
| --- | --- | --- |
| Update news | `finance-mcp cls_news_download` | The last 24 hours on the first run, then incremental updates |
| Refresh recent days | `finance-mcp cls_news_download days=2` | Yesterday and today in Shanghai time |
| Refresh news for a specific date | `finance-mcp cls_news_download start=2026-01-01 end=2026-01-02` | January 1 in Shanghai time |
| Update the default pair | `finance-mcp binance_klines_download` | The last 24 hours for BTCUSDT on the first run, then incremental updates |
| Specify the pair and day count | `finance-mcp binance_klines_download symbol=BTCUSDT days=1` | Closed one-minute candles from the last 24 hours |
| Download by UTC date | `finance-mcp binance_klines_download symbol=ETHUSDT start=2026-01-01 end=2026-01-02` | ETHUSDT one-minute candles for January 1 UTC |

News downloads report how many articles were inserted, updated or unchanged. Candle downloads return a row count and paths to changed files. The checks below use `BTCUSDT`, `days=1` and the default workspace.

### Check the result

1. Check that `success` is `true`. If the call failed, check `metadata.error.code` in the [job reference](tools.md).
2. A complete 24-hour response has `answer.rows = 1440`. This includes minutes already on disk.
3. Find the paths in `answer.files` under `.finance-mcp/resource/binance_klines/BTCUSDT/`. A run crossing UTC midnight can write two files. An unchanged run can return an empty list.

Print the last three candles in your most recent file from the server launch directory.

```python
from pathlib import Path

import pandas as pd

root = Path(".finance-mcp/resource/binance_klines/BTCUSDT")
latest = max(root.glob("*/*/*.parquet"))
print(pd.read_parquet(latest, columns=["open_time", "close"]).tail(3))
```

### Generate an agent skill

With the service running, use terminal B to save a guide. Copy the `.finance-mcp/generated-skills/finance-mcp/` folder to your agent’s skills directory and give it CLI or MCP access.

<!-- example skill -->

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> Download the latest CLS news. Summarize five articles with timestamps and source links. Keep my reading position unchanged.

The guide lists CLI commands and MCP tools visible to the caller. See the [bundled skill and field notes](agents.md) for revisions, cursors and day boundaries. Omit `consumer` to preserve the reading position.

### Check status and stop

Run these from the service launch directory. Repeat `workspace_dir=…` if you changed the workspace.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[Four interfaces](api.md) · [Generate a skill](agents.md) · [Documentation](index.md)
