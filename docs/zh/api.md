# CLI、MCP、HTTP 与 Python SDK

[English](../en/api.md)

先用 CLI 读取最近 5 条已保存的财联社快讯，保留阅读进度。接入其他客户端时，沿用同一份查询条件。

**终端 A** 启动服务并保持运行。

```sh
finance-mcp start
```

**终端 B** 通过 CLI、MCP 或 HTTP 调用 `news_read`，读取服务端已保存的快讯。默认地址为 `http://127.0.0.1:8080`，本机无需令牌。自定义地址或开启鉴权时，按[快速开始](quickstart.md)设置 `FLOWLLM_URL` 和 `FLOWLLM_TOKEN`。Python SDK 可以直接读取本地文件。

新工作区的 `answer.items` 为 `[]`。要查看正文，先运行 `finance-mcp run news_download 'sources=["cls"]'`。省略 `consumer` 时，重复查询不会推进阅读进度。

| 客户端 | 调用入口 | 成功后在哪里取快讯 |
| --- | --- | --- |
| CLI | `finance-mcp news_read` | `answer.items` |
| MCP | `/mcp` 下的 `news_read` 工具 | `result.structured_content["answer"]["items"]` |
| HTTP | `POST /jobs/news_read` | 响应中的 `answer.items` |
| Python SDK | `app.call("news_read", …)` | 本地进程中的 `result.answer["items"]` |

## CLI

<!-- example cli -->

```sh
finance-mcp news_read source=cls limit=5
```

用 `finance-mcp help name=news_read` 查看参数。`limit=5` 对应 JSON 数字 `5`。`finance-mcp start` 用于启动服务，查询里的 `start` 则指定起始日期。例如，`finance-mcp news_read source=cls start=2026-01-01 end=2026-01-03 limit=5` 会读取北京时间 1 月 1 日和 2 日的最多 5 条快讯。

## MCP

在 MCP 客户端选择 Streamable HTTP，填写 `http://127.0.0.1:8080/mcp`。选择工具 `news_read`，传入 `{"source":"cls","limit":5}`。如果服务启用了鉴权，再填写 Bearer Token。下面的 Python 示例会从环境变量读取地址和令牌。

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
        result = await client.call_tool("news_read", {"source": "cls", "limit": 5})
        print(result.structured_content["answer"])


asyncio.run(main())
```

## HTTP

向 `POST /jobs/任务名` 发送 JSON 对象。正文只包含任务参数。

<!-- example http -->

```sh
# 本机默认免鉴权
curl --json '{"source":"cls","limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"

# 可选：开启鉴权时，改用下面这条命令
# curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"source":"cls","limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

启用鉴权时给 curl 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。先检查 `success`，成功后读取 `answer.items`，失败时查看 `metadata.error.code`。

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

远程下载需要在服务端与客户端设置 `FLOWLLM_TOKEN`，MCP 客户端使用同一令牌。SDK 本地执行。

```sh
finance-mcp market_download 'datasets=["binance_daily"]' days=1
```

```sh
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"datasets":["binance_daily"],"days":1}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/market_download"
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

[任务参考](tools.md) · [生成 Skill 和接入 Agent](agents.md) · [文档首页](index.md)
