# Quickstart

[中文](../zh/quickstart.md)

Use Python 3.11 or newer on Linux or macOS. Activate the same Python environment in both terminals.

**1. Install Finance MCP**

For a published release that supports these examples, run `python -m pip install -U "finance-mcp>=0.2.0"`. To run from source, use the following commands.

<!-- example setup -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install -e .
```

**2. Start the service in terminal A and leave it running**

<!-- example start -->

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# Optional on loopback. Uncomment and replace the token to enable authentication.
# export FLOWLLM_TOKEN="<your-private-token>"

# Host and port are optional. For these defaults, run finance-mcp start.
finance-mcp start service.host=127.0.0.1 service.port=8080
```

All three data jobs are callable by default. Startup does not download data.

**The local service needs no token by default.** Once the server has `FLOWLLM_TOKEN` or role credentials, all remote calls require a token, including health checks. The CLI reads its environment. HTTP and MCP use `Authorization: Bearer <token>`. Non-loopback listeners require authentication.

To switch ports, run `finance-mcp daemon stop` in the launch directory, then start with `finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp`. Run `export FLOWLLM_URL=http://127.0.0.1:8090` in terminal B. The CLI, HTTP and MCP examples below all use this address.

**3. Check readiness and make a call in terminal B**

<!-- example run -->

```sh
# Optional. Override the service root if the host or port changed.
# export FLOWLLM_URL="http://127.0.0.1:8080"
# Required only for authenticated services. Use a valid token for this server.
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp health_check
finance-mcp cls_news_read limit=5
```

Check that `answer.ready` is `true`. The second command reads up to five saved articles. A new workspace returns an empty list without contacting a data provider.

Successful response, abbreviated · [Response fields](tools.md)

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "cls_news_read" }
}
```

## Four ways to call the app

Read up to five recent articles without advancing a cursor. An empty workspace returns `{"items": []}`. To see article text, run `finance-mcp cls_news_download` first.

CLI, HTTP and MCP use the service in terminal A.

### CLI

```sh
finance-mcp cls_news_read limit=5
```

### HTTP

If authentication is enabled, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to `curl`.

```sh
curl --json '{"limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

### MCP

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

### Python SDK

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

## Download news and minute candles

Once the server can reach the providers, run these commands in terminal B.

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

Read the news in `answer.items`. The candle job returns a row count and paths to changed files. Prices live on the **server** under `.finance-mcp/resource/binance_klines/BTCUSDT/`.

## Check the result

1. Look for `success: true`. If the call failed, check `metadata.error.code` in the [job reference](tools.md).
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

## Generate an agent skill

With the service running, use terminal B to save a guide. Copy the `.finance-mcp/generated-skills/finance-mcp/` folder to your agent’s skills directory and give it CLI or MCP access.

<!-- example skill -->

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> Download the latest CLS news. Summarize five articles with timestamps and source links. Keep my reading position unchanged.

The guide lists CLI commands and MCP tools visible to the caller. See the [bundled skill and field notes](agents.md) for revisions, cursors and day boundaries. Omit `consumer` to preserve the reading position.

## Check status and stop

Run these from the service launch directory. Repeat `workspace_dir=…` if you changed the workspace.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

For a one-off local run, use `finance-mcp start job=cls_news_read limit=5`. The `start job=…` form runs in the current process and exits without contacting the service.

[Four interfaces](api.md) · [Generate a skill](agents.md) · [Documentation](index.md)
