# CLI、MCP、HTTP 与 Python SDK

[English](../en/api.md)

先用 CLI 读取最近 5 条已保存的财联社快讯，保留阅读进度。接入其他客户端时，沿用同一份查询条件。

先按[快速开始](quickstart.md)完成安装。前三种客户端共用服务。只用进程内 SDK 查询本地工作区时，可以跳过两个终端的服务操作。

**终端 A** 启动服务并保持运行。

```sh
finance-mcp start
```

**终端 B** 通过 CLI、MCP 或 HTTP 调用 `news_read`，读取服务端已保存的快讯。默认地址为 `http://127.0.0.1:8080`，本机无需令牌。自定义地址或开启鉴权时，按[服务配置](configuration.md)设置 `FINANCE_MCP_URL` 和 `FINANCE_MCP_TOKEN`。Python SDK 可以直接读取本地文件。

新工作区会返回空的 `items` 列表。`news_read` 不会推进阅读进度。需要增量或修订时，使用 `news_read_changes` 并指定 `consumer=desk` 或 `'cursor=""'` 其中之一。详情见[订阅指南](news.md)。

| 客户端 | 调用入口 | 成功后在哪里取快讯 |
| --- | --- | --- |
| CLI | `finance-mcp news_read` | `items` 或加 `--json` 后的 `answer.items` |
| MCP | `/mcp` 下的 `news_read` 工具 | `result.structured_content["answer"]["items"]` |
| HTTP | `POST /jobs/news_read` | 响应中的 `answer.items` |
| Python SDK | `app.call("news_read", …)` | 本地进程中的 `result.answer["items"]` |

## CLI

<!-- example cli -->

```sh
finance-mcp news_read source=cls limit=5
```

用 `finance-mcp help name=news_read` 查看参数。`limit=5` 对应 JSON 数字 `5`。`finance-mcp start` 用于启动服务，查询里的 `start` 则指定起始日期。例如，`finance-mcp news_read source=cls start=2026-01-01 end=2026-01-03 limit=5` 会读取北京时间 1 月 1 日和 2 日的最多 5 条快讯。

使用 `--output news.json` 把结果写到本机文件，加 `--json` 会在终端显示完整响应，文件仍只保存业务结果。只读本地工作区时，运行 `finance-mcp run news_read source=cls limit=5`。该命令不会启动定时任务。

## MCP

在 MCP 客户端选择 Streamable HTTP，填写 `http://127.0.0.1:8080/mcp`。选择工具 `news_read`，传入 `{"source":"cls","limit":5}`。如果服务启用了鉴权，再填写 Bearer Token。下面的 Python 示例会从环境变量读取地址和令牌。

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

向 `POST /jobs/任务名` 发送 JSON 对象。正文只包含任务参数。

<!-- example http -->

```sh
# Default local service
curl --json '{"source":"cls","limit":5}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/news_read"

# For authenticated services, use this command instead
# curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"source":"cls","limit":5}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

启用鉴权时给 curl 加上 `-H "Authorization: Bearer $FINANCE_MCP_TOKEN"`。先检查 `success`，成功后读取 `answer.items`，失败时查看 `metadata.error.code`。

## Python SDK

SDK 在当前 Python 进程中创建应用，无需后台服务、端口或令牌。默认读取当前目录下的 `.finance-mcp/`。在同一台机器上，可以传入 `FinanceMcpApp(workspace={"root": "/absolute/path/to/.finance-mcp"})` 读取同一份文件。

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

## 换成下载 K 线

远程下载需要在[服务配置](configuration.md)中开放 `finance-market.market_download`，并在服务端和客户端设置相同的 `FINANCE_MCP_TOKEN`。MCP 客户端带令牌。SDK 可直接在进程内调用此任务。

```sh
finance-mcp market_download 'datasets=["binance_daily"]' days=1
```

```sh
curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"datasets":["binance_daily"],"days":1}' "${FINANCE_MCP_URL:-http://127.0.0.1:8080}/jobs/market_download"
```

在上面的 MCP 或 SDK 示例中，只需替换调用和打印结果的两行。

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

下载返回行数和改写的相对路径。用[分钟线指南](klines.md)中的代码在任务执行端打开 Parquet 文件。结束示例时在启动目录运行 `finance-mcp daemon stop`。

[任务参考](tools.md) · [安装 Skill 和接入 Agent](agents.md) · [文档首页](index.md)
