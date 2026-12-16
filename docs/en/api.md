# Four interfaces

[中文](../zh/api.md)

**Terminal A** starts the service. Leave it running. With the defaults you can also run `finance-mcp start`.

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# Optional on loopback. Uncomment and replace the token to enable authentication.
# export FLOWLLM_TOKEN="<your-private-token>"

# Host and port are optional. For these defaults, run finance-mcp start.
finance-mcp start service.host=127.0.0.1 service.port=8080
```

The default listener is `http://127.0.0.1:8080` on this machine. No token is needed until you set `FLOWLLM_TOKEN` on the server or configure role tokens. Then every remote request, including health checks, needs a valid token. The CLI reads it from the environment. HTTP and MCP use Bearer authentication. Binding to a non-loopback address requires authentication.

If the host or port changes, set `FLOWLLM_URL` in terminal B to the service root without a trailing slash. In a separate MCP client, use the new address with `/mcp` appended. See [startup options and authentication](configuration.md).

In **terminal B**, set `FLOWLLM_TOKEN` if authentication is enabled, then check readiness with `finance-mcp health_check`. Look for `answer.ready=true`. The four examples call `cls_news_read`. Skip startup and the health check for the embedded SDK.

CLI, MCP and HTTP all read the server’s workspace. A fresh workspace returns `{"items":[]}`. To see actual news, run `finance-mcp cls_news_download` in terminal B first. Omit `consumer` to repeat a query without advancing any cursor.

## CLI

<!-- example cli -->

```sh
# Optional. Override the service root if the host or port changed.
# export FLOWLLM_URL="http://127.0.0.1:8080"
# Required only for authenticated services. Use a valid token for this server.
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp cls_news_read limit=5
```

Inspect parameters with `finance-mcp help name=cls_news_read`. The CLI converts `limit=5` to the JSON number `5`. Leave `start` out of client commands.

## MCP

In an MCP client, select Streamable HTTP and enter `http://127.0.0.1:8080/mcp`. Call `cls_news_read` with `{"limit":5}`. Set a Bearer token if authentication is enabled. This Python example reads the optional URL and token from the environment.

<!-- example mcp -->

```python
import asyncio
import os
from fastmcp import Client


async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        print([tool.name for tool in await client.list_tools()])
        result = await client.call_tool("cls_news_read", {"limit": 5})
        print(result.structured_content["answer"])


asyncio.run(main())
```

## HTTP

POST a JSON object to `/<job>`. Include only job arguments in the body.

<!-- example http -->

```sh
# Default local service
curl --json '{"limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"

# For authenticated services, use this command instead
# curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

For authenticated calls, add `-H "Authorization: Bearer $FLOWLLM_TOKEN"` to curl. Check `success` first. Read `answer.items` on success or `metadata.error.code` on failure.

## Python SDK

The SDK creates the app in the current Python process. It needs no server, port or token. It reads `.finance-mcp/` in the current directory. On the same machine you can point `FinanceMcpApp(workspace_dir="/absolute/path/to/.finance-mcp")` at the same files.

<!-- example sdk -->

```python
import asyncio
from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("cls_news_read", limit=5)
        print(result.answer if result.success else result.metadata["error"])


asyncio.run(main())
```

## Switch to a candle download

Change the job to `binance_klines_download` and pass a symbol and day count. The following examples contact Binance.

```sh
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

```sh
curl --json '{"symbol":"BTCUSDT","days":1}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/binance_klines_download"
```

In the MCP or SDK example above, replace the call and print statement with the corresponding lines below.

**MCP**

```python
result = await client.call_tool("binance_klines_download", {"symbol": "BTCUSDT", "days": 1})
print(result.structured_content)
```

**Python SDK**

```python
result = await app.call("binance_klines_download", symbol="BTCUSDT", days=1)
print(result.answer if result.success else result.metadata["error"])
```

The job returns a row count and relative paths to changed files. Open Parquet files on the machine that ran the job using the [candle guide](klines.md). When finished, run `finance-mcp daemon stop` from the launch directory.

[Job reference](tools.md) · [Generate a skill and connect an agent](agents.md) · [Documentation](index.md)
