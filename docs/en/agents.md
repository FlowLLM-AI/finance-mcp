# Connect an agent

[中文](../zh/agents.md)

The four examples below read the same catalog. Start the service in a separate terminal for CLI, MCP and HTTP.

```sh
finance-mcp start
```

## CLI

```sh
finance-mcp data_notes
```

## MCP

Use Streamable HTTP at `http://127.0.0.1:8080/mcp`. The client sends `tools/call` with `name="data_notes"` and empty arguments.

```python
import asyncio
from fastmcp import Client


async def catalog():
    async with Client("http://127.0.0.1:8080/mcp") as client:
        reply = await client.call_tool("data_notes", {})
        print(reply.structured_content["answer"])


asyncio.run(catalog())
```

## HTTP

```sh
curl --json '{}' http://127.0.0.1:8080/data_notes
```

## Python SDK

The SDK opens the workspace directly. Pass the full `key` from `data_list` to `data_read` so you get the selected revision even after a correction.

```python
import asyncio
from finance_mcp import FinanceMcpApp


async def inspect():
    async with FinanceMcpApp() as app:
        catalog = await app.call("data_notes")
        print(catalog.answer)
        listing = await app.call("data_list", connector="daily", limit=1)
        if listing.success and listing.answer["items"]:
            key = listing.answer["items"][0]["key"]
            record = await app.call("data_read", **key)
            print(record.answer if record.success else record.metadata["error"])


asyncio.run(inspect())
```

## SKILL.md

With the service running, `finance-mcp build_skill --output SKILL.md` saves the guide visible to the current caller.

Generate `skills/finance-mcp/SKILL.md` from the configuration you deploy. The guide lists published jobs and arguments. Keep generated files outside version control.

```sh
finance-mcp start job=build_skill --output skills/finance-mcp/SKILL.md
```

To share a client with other servers, set the same prefix during generation and startup. The MCP tool becomes `finance_data_notes`. CLI, HTTP, Python and access rules still use `data_notes`. Use `language=zh` on `data_notes` independently of the guide language.

```sh
finance-mcp start job=build_skill service.mcp.prefix=finance_ --output skills/finance-mcp/SKILL.md
finance-mcp start service.mcp.prefix=finance_
```
