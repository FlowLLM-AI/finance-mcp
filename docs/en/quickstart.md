# Quickstart

[中文](../zh/quickstart.md)

Install from the repository, start a local service and ask it for the news catalog. This first query works even in an empty workspace.

Open two terminals on Linux or macOS and use the same Python 3.11+ environment in both. **For your first run, copy just the first code block in each step.** Starting the service contacts providers, writes to the workspace and uses configured provider quotas.

## 1. Install Finance MCP from the repository root

<!-- example setup -->

```sh
python -m pip install .
```

<details>
<summary>Other ways to install, including cloning the repository</summary>

Choose one of these alternatives if needed.

| Goal | Install command | What changes |
| --- | --- | --- |
| Create a virtual environment | `python3 -m venv .venv && source .venv/bin/activate && python -m pip install .` | Run `source .venv/bin/activate` from the same directory in terminal B too |
| Use uv | `uv pip install .` | Use your active virtual environment |
| Install from GitHub | `git clone https://github.com/FlowLLM-AI/finance-mcp.git && cd finance-mcp && pip install -e .` | With `-e`, restart the service to pick up Python source changes |
| Install a copy from the repository root | `pip install .` | Reinstall after changing the source |
| Develop and test from the repository root | `pip install -e '.[dev]'` | Includes testing, type checking and formatting tools |

</details>

## 2. Start the service in terminal A and leave it running

<!-- example start -->

```sh
finance-mcp start
```

The default address is `http://127.0.0.1:8080`. The catalog and news examples below work without a token by default. Through the service, downloads, live quotes and Tushare partition reads and checks require [service authentication](configuration.md). Finance MCP stores data under `.finance-mcp/resource/` in the launch directory. The first collection runs in the background. Skip to [step 3](#3-list-sources-in-terminal-b) to try a local read.

<details>
<summary>Optional settings for ports, authentication and schedules</summary>

### Change the address, workspace or token

Pick one row. Start the service in terminal A, then run the matching command in terminal B. To reuse a port or workspace, press `Ctrl+C` in terminal A to stop the previous service first.

| Goal | Terminal A · Start | Terminal B · Call |
| --- | --- | --- |
| Set the default address explicitly | `finance-mcp start service.host=127.0.0.1 service.port=8080` | `finance-mcp news_read source=cls limit=5` |
| Use another port if 8080 is busy | `finance-mcp start service.port=8090` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp news_read source=cls limit=5` |
| Run a second instance alongside the first | `finance-mcp start workspace.root=.news2 service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp news_read source=cls limit=5` |
| Set several fields with a JSON object | `finance-mcp start 'service={"host":"127.0.0.1","port":8090}'` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp news_read source=cls limit=5` |
| Require a token | `FLOWLLM_TOKEN='<token>' finance-mcp start` | `FLOWLLM_TOKEN='<token>' finance-mcp news_read source=cls limit=5` |
| Choose a different server token variable | `NEWS_TOKEN='<token>' finance-mcp start service.token_env=NEWS_TOKEN` | `FLOWLLM_TOKEN='<token>' finance-mcp news_read source=cls limit=5` |

Set `FLOWLLM_URL` to the service root without `/jobs/news_read` or `/mcp`. A variable before a command applies only to that call. To keep using port 8090, run `export FLOWLLM_URL=http://127.0.0.1:8090` in terminal B. Run `unset FLOWLLM_URL` to restore the default.

For the token examples, run `openssl rand -hex 32` once and replace both `<token>` placeholders with the same value. The last row changes the variable name on the server only. The client still reads `FLOWLLM_TOKEN`. Access from another machine requires authentication. See [deployment and authentication](configuration.md).

<details>
<summary>Combine a custom port, a separate workspace and authentication</summary>

Start the service in its own workspace in terminal A.

```sh
FLOWLLM_TOKEN='<token>' finance-mcp start service.host=127.0.0.1 service.port=8090 workspace.root=.news2
```

Use the same token in terminal B. Both the CLI and HTTP calls read up to five articles from `.news2`.

```sh
export FLOWLLM_URL=http://127.0.0.1:8090
export FLOWLLM_TOKEN='<token>'
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"source":"cls","limit":5}' "$FLOWLLM_URL/jobs/news_read"
```

For MCP, connect to `http://127.0.0.1:8090/mcp` with the same Bearer token and call `news_read` with `{"source":"cls","limit":5}`. The Python MCP example in step 3 reads the environment variables above.

When finished, run `finance-mcp daemon stop workspace.root=.news2` in the launch directory and `unset FLOWLLM_URL FLOWLLM_TOKEN` in terminal B.

</details>

### Control access to data jobs

| Goal | Terminal A · Start | Result |
| --- | --- | --- |
| Hide market downloads | `finance-mcp start jobs.market_download.exposure=internal` | Scheduled collection continues |
| Hide market reads from MCP | `finance-mcp start jobs.market_read.exposure=http` | CLI and HTTP can still call `market_read` |
| Change the MCP path | `finance-mcp start service.mcp.path=/tools` | Connect your MCP client to `http://127.0.0.1:8080/tools` |
| Prefix MCP tool names | `finance-mcp start service.mcp.prefix=demo_` | Call `demo_news_read` in MCP and `news_read` in CLI and HTTP |
| Disable MCP | `finance-mcp start service.mcp.enabled=false` | CLI and HTTP can still call `news_read` |

<details>
<summary>Save settings in YAML and override the port on the command line</summary>

Save the following as `app.yaml`. Run both terminals from the directory containing that file.

```yaml
workspace: {root: .news2}
service:
  port: 8090
  mcp:
    prefix: demo_
```

| Goal | Terminal A · Start | Terminal B · Call |
| --- | --- | --- |
| Share one configuration file | `finance-mcp start --config app.yaml` | `finance-mcp news_read source=cls --config app.yaml limit=5` |
| Override the port for one run | `finance-mcp start --config app.yaml service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp news_read source=cls --config app.yaml limit=5` |

At startup, command-line options override YAML settings. For client calls, `FLOWLLM_URL` overrides the address in the file. Run `finance-mcp daemon stop --config app.yaml` to stop the service in this workspace. [More configuration options](configuration.md)

</details>

<details>
<summary>Adjust automatic downloads</summary>

[All 19 schedules](configuration.md) are on by default. Startup collects news, calendars, BTC, WTI and metal snapshots and checks BTC gaps. Daily metals require `GOLD_API_KEY`. Scheduled Tushare calls use the account quota for `TUSHARE_TOKEN`. Missing credentials skip the corresponding collection.

Use `finance-mcp start schedules.market_spot_cron.enabled=false` to disable only metal snapshots. For a local read without running schedules, use `finance-mcp run news_read source=cls limit=5`.

</details>

</details>

## 3. List sources in terminal B

<!-- example run -->

```sh
finance-mcp news_catalog
```

With the default permissions, look for `success: true` and `answer.cls.history: true`. The second value means CLS supports historical downloads. To see what the service has saved, run the following command.

```sh
finance-mcp news_read source=cls limit=5
```

This reads up to five saved articles. Before the first batch is saved, `answer.items` is `[]`. Omit `consumer` to preview articles newest first without changing your position. With `consumer`, the reader starts with the oldest day that has unread articles, reads in file order and saves a single position per source.

If the connection fails, check terminal A for the listening port and [point the client to that address](configuration.md). If the call succeeds with no rows, [check the last successful collection](news.md).

<details>
<summary>Read by date, save a cursor or export JSON</summary>

If you only want to inspect definitions without starting the service or downloading anything, run one of these local commands from the repository root.

```sh
finance-mcp run news_catalog
finance-mcp run market_catalog
finance-mcp run tushare_catalog
```

| Goal | Command | Result |
| --- | --- | --- |
| Use the defaults | `finance-mcp news_read source=cls` | Up to 50 recent articles across all saved dates |
| Check today | `finance-mcp news_read source=cls days=1 limit=5` | Up to five articles from today in Shanghai time |
| Select a date range | `finance-mcp news_read source=cls start=2026-01-01 end=2026-01-03 limit=10` | Up to ten articles from January 1 and 2 in Shanghai time |
| Resume reading | `finance-mcp news_read source=cls consumer=desk limit=5` | Run again to continue from the last saved position |
| Keep the cursor in your app | `finance-mcp news_read source=cls 'cursor=""' limit=5` | Save `next_cursor` after processing |
| Use another reader | `finance-mcp news_read source=cls 'consumer=News Team' limit=5` | Quote names with spaces. Each reader has independent positions |
| Export a query | `finance-mcp news_read source=cls limit=5 --output news.json` | The client saves the object containing `items` to disk. The `answer` field contains `news.json` |
| Run once without a service | `finance-mcp run news_read source=cls limit=5` | Reads the default workspace in the current directory and exits |
| Export from a local workspace | `finance-mcp run news_read --config app.yaml source=cls limit=5 --output news.json` | Reads from `.news2` and writes `news.json` |

Use a positive integer for `limit`. Choose `days` from 1 to 3660 including today, or provide both `start` and `end`. The range includes the start date and excludes the end date. The two forms are mutually exclusive. A `consumer` name can have 1 to 128 characters. See [reading order and cursors](news.md) and the [job reference](tools.md).

</details>

<details>
<summary>See the abbreviated response for an empty workspace</summary>

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "news_read" }
}
```

</details>

<details>
<summary>Try the query in CLI, HTTP, MCP or Python</summary>

### Four ways to call the app

All four examples read up to five saved articles without advancing a cursor. CLI and HTTP return the full JSON response with articles in `answer.items`. The MCP and Python SDK examples print `answer`, which looks like `{'items': []}` in a new workspace.

These examples use the defaults from step 2. CLI, HTTP and MCP connect to the service in terminal A.

#### CLI

```sh
finance-mcp news_read source=cls limit=5
```

#### HTTP

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

#### MCP

Call `news_read` over Streamable HTTP. In an existing MCP client, pass `{"source":"cls","limit":5}` as the tool arguments.

```python
import asyncio
import os
from fastmcp import Client

async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        result = await client.call_tool("news_read", {"source": "cls", "limit": 5})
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
        result = await app.call("news_read", source="cls", limit=5)
        print(result.answer)

asyncio.run(main())
```

[API details and more examples](api.md) · [Startup options and authentication](configuration.md)

</details>

<details>
<summary>Download data and check for gaps (uses the network)</summary>

### Download news and market data

Run these local commands in the server launch directory. For remote downloads use an authenticated service and remove `run` from the commands.

| Goal | Command | Range |
| --- | --- | --- |
| Update news | `finance-mcp run news_download 'sources=["cls"]'` | The last 24 hours on the first run, then incremental updates |
| Refresh recent days | `finance-mcp run news_download 'sources=["cls"]' days=2` | Yesterday and today in Shanghai time |
| Refresh news for a specific date | `finance-mcp run news_download 'sources=["cls"]' start=2026-01-01 end=2026-01-02` | January 1 in Shanghai time |
| Update the default pair | `finance-mcp run market_download 'datasets=["binance_1min"]'` | The last 24 hours for BTCUSDT on the first run, then incremental updates |
| Specify the pair and day count | `finance-mcp run market_download 'datasets=["binance_1min"]' 'symbols=["BTCUSDT"]' days=1` | Closed one-minute candles from the last 24 hours |
| Download by UTC date | `finance-mcp run market_download 'datasets=["binance_1min"]' 'symbols=["ETHUSDT"]' start=2026-01-01 end=2026-01-02` | ETHUSDT one-minute candles for January 1 UTC |
| Download daily candles | `finance-mcp run market_download 'datasets=["binance_daily"]' days=7` | Last 7 complete Shanghai days |

News downloads report how many articles were inserted, updated or unchanged. Candle downloads return a row count and paths to changed files. The checks below use `BTCUSDT`, `days=1` and the default workspace.

### Check the result

Check `success` and inspect `metadata.error` if it is false. A full 24 hours of BTC minutes gives `answer[0].rows = 1440` including overlap. Paths in `answer[0].files` are relative to `resource/market/`. Query closed daily candles and minute gaps with the same client.

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
```

</details>

<details>
<summary>Connect an agent with a generated Skill</summary>

### Generate an agent skill

With the service running, use terminal B to save a guide. Copy the `.finance-mcp/generated-skills/finance-mcp/` folder to your agent’s skills directory and give it CLI or MCP access.

<!-- example skill -->

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> Download the latest CLS news. Summarize five articles with timestamps and source links. Keep my reading position unchanged.

The guide lists CLI commands and MCP tools visible to the caller. See the [field notes](field-notes.md) for revisions, cursors and day boundaries. Omit `consumer` to preserve the reading position.

</details>

### Check status and stop

Run these from the service launch directory. Repeat `workspace.root=…` if you changed the workspace.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[Four interfaces](api.md) · [Generate a skill](agents.md) · [Documentation](index.md)
