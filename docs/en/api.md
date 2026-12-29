# CLI, MCP, HTTP and Python SDK

[中文](../zh/api.md)

Read the latest five saved CLS articles without advancing a cursor. Start with the CLI example, then reuse the same query in the client your agent uses.

Follow the [installation steps](quickstart.md) first. The first three clients share a service. For an in-process SDK query, skip both terminal steps and use a local workspace.

**Terminal A**　The command below starts default collection and contacts providers. To compare clients against saved news only, use the [news configuration with polling disabled](configuration.md#pick-the-smallest-access-scope). Leave the service running.

```sh
finance-mcp start
```

In **terminal B**, call `news_read` via CLI, MCP or HTTP to read articles saved on the server. The default address is `http://127.0.0.1:8080` and local calls need no token. For a custom address or authentication, follow the [configuration guide](configuration.md) to set `FINANCE_MCP_URL` and `FINANCE_MCP_TOKEN`. The Python SDK can read local files on its own.

An empty workspace returns `{"items": []}` before the first collection. All four examples use `news_read`, so you can repeat them without advancing a reader. For [incremental updates](news.md), use `news_read_changes`.

| Client | Target | Where to find the articles |
| --- | --- | --- |
| CLI | `finance-mcp news_read` | `items` or `answer.items` with `--json` |
| MCP | `/mcp`, tool `news_read` | `result.structured_content["answer"]["items"]` |
| HTTP | `POST /jobs/news_read` | `answer.items` in the response |
| Python SDK | `app.call("news_read", …)` | `result.answer["items"]` in the local process |

## CLI

<!-- example cli -->

```sh
finance-mcp news_read source=cls limit=5
```

Inspect parameters with `finance-mcp help name=news_read`. The CLI converts `limit=5` to the JSON number `5`. The command `finance-mcp start` launches the service. In a query, `start` sets the first date. For example, `finance-mcp news_read source=cls start=2026-01-01 end=2026-01-03 limit=5` reads up to five articles from January 1 and 2 in Shanghai time.

Append `--output news.json` to write the result to a local file. Use `--json` to print the full response in the terminal. The file still contains only the answer. To read a local workspace directly without starting schedules, run `finance-mcp run news_read source=cls limit=5`.

## MCP

In an MCP client, select Streamable HTTP and enter `http://127.0.0.1:8080/mcp`. Call `news_read` with `{"source":"cls","limit":5}`. Set a Bearer token if authentication is enabled. This Python example reads the optional URL and token from the environment.

<!-- example mcp -->

```python
import asyncio
import os
from fastmcp import Client


async def main():
    url = os.getenv("FINANCE_MCP_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FINANCE_MCP_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        print([tool.name for tool in await client.list_tools()])
        result = await client.call_tool("news_read", {"source": "cls", "limit": 5})
        print(result.structured_content["answer"])


asyncio.run(main())
```

## HTTP

POST a JSON object to `/jobs/<job>`. Include only job arguments in the body.

<!-- example http -->

```sh
# Default local service
curl --json '{"source":"cls","limit":5}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/news_read"

# For authenticated services, use this command instead
# curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"source":"cls","limit":5}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

For authenticated calls, add `-H "Authorization: Bearer $FINANCE_MCP_TOKEN"` to curl. Check `success` first. Read `answer.items` on success or `metadata.error.code` on failure.

## Python SDK

The SDK creates the app in the current Python process. It needs no server, port or token. It reads `.finance-mcp/` in the current directory. On the same machine you can point `FinanceMcpApp(workspace={"root": "/absolute/path/to/.finance-mcp"})` at the same files.

<!-- example sdk -->

```python
import asyncio
from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        print(result.answer if result.success else result.metadata["error"])


asyncio.run(main())
```

## Switch to a candle download

For a remote download, enable `market_download` in [the service configuration](configuration.md) and set `FINANCE_MCP_TOKEN` on both server and client. Use an authenticated MCP client. The SDK can call this job internally.

```sh
finance-mcp market_download 'datasets=["binance_daily"]' days=1
```

```sh
curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"datasets":["binance_daily"],"days":1}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/market_download"
```

In the MCP or SDK example above, replace the call and print statement with the corresponding lines below.

**MCP**

```python
result = await client.call_tool("market_download", {"datasets": ["binance_daily"], "days": 1})
print(result.structured_content)
```

**Python SDK**

```python
result = await app.call("market_download", datasets=["binance_daily"], days=1)
print(result.answer if result.success else result.metadata["error"])
```

The job returns a row count and relative paths to changed files. Open Parquet files on the machine that ran the job using the [candle guide](klines.md). When finished, run `finance-mcp daemon stop` from the launch directory.

[Install a Skill and connect an agent](agents.md)
