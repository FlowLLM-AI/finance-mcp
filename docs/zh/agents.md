# 接入 Agent

[English](../en/agents.md)

下面四个示例读取同一份数据目录。使用 CLI、MCP 或 HTTP 时，先在单独的终端启动服务。

```sh
finance-mcp start
```

## CLI

```sh
finance-mcp data_notes
```

## MCP

通过 Streamable HTTP 连接 `http://127.0.0.1:8080/mcp`。客户端发送 `tools/call`，工具名为 `data_notes`，参数为空对象。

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

SDK 直接打开工作区。将 `data_list` 返回的完整 `key` 传给 `data_read`，即使后续出现修订，也能读取所选版本。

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

已启动服务时，`finance-mcp build_skill --output SKILL.md` 可直接保存当前身份可见的指南。

用部署时的配置生成 `skills/finance-mcp/SKILL.md`。指南列出对外开放的任务和参数。生成文件无需提交。

```sh
finance-mcp start job=build_skill language=zh --output skills/finance-mcp/SKILL.md
```

多个服务共用一个客户端时，生成和启动都要使用相同前缀。MCP 工具名变为 `finance_data_notes`。CLI、HTTP、Python 和权限规则仍使用 `data_notes`。要读中文经验，调用 `data_notes` 时单独传 `language=zh`。

```sh
finance-mcp start job=build_skill service.mcp.prefix=finance_ language=zh --output skills/finance-mcp/SKILL.md
finance-mcp start service.mcp.prefix=finance_
```
