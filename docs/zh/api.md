# 四种接入方式

[English](../en/api.md)

**终端 A** 启动服务并保持运行。用默认值时也可以直接执行 `finance-mcp start`。

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# 可选：本机默认免鉴权。启用鉴权时取消下一行注释并替换令牌
# export FLOWLLM_TOKEN="<your-private-token>"

# 地址和端口均可选。使用默认值时可简写为 finance-mcp start
finance-mcp start service.host=127.0.0.1 service.port=8080
```

默认只监听本机 `http://127.0.0.1:8080`，未配置鉴权时无需 token。服务端设置 `FLOWLLM_TOKEN` 或配置角色令牌后，所有远程请求都要带有效 token，包括健康检查。CLI 从环境变量读取，HTTP 和 MCP 使用 Bearer 认证。监听非回环地址必须配置鉴权。

更换地址或端口时，将终端 B 的 `FLOWLLM_URL` 设为服务根地址（不带末尾的 `/`）。独立的 MCP 客户端需要单独配置新地址和 `/mcp` 路径。详见[启动参数与鉴权](configuration.md)。

**终端 B** 在启用鉴权时先设置 `FLOWLLM_TOKEN`，然后用 `finance-mcp health_check` 确认 `answer.ready=true`。以下四种方式都调用 `cls_news_read`。使用进程内 SDK 时可以跳过启动和健康检查。

CLI、MCP 和 HTTP 都读取服务端的工作区。新工作区会返回 `{"items":[]}`。要看真实快讯，先在终端 B 运行 `finance-mcp cls_news_download`。省略 `consumer` 时重复查询不会改变阅读进度。

## CLI

<!-- example cli -->

```sh
# 可选：改了地址或端口时，填服务根地址
# export FLOWLLM_URL="http://127.0.0.1:8080"
# 仅在服务启用鉴权时必填，使用服务端认可的令牌
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp cls_news_read limit=5
```

用 `finance-mcp help name=cls_news_read` 查看参数。`limit=5` 对应 JSON 数字 `5`。`start` 只出现在启动命令中。

## MCP

在 MCP 客户端选择 Streamable HTTP，填写 `http://127.0.0.1:8080/mcp`。选择工具 `cls_news_read`，传入 `{"limit":5}`。如果服务启用了鉴权，再填写 Bearer Token。下面的 Python 示例会从环境变量读取地址和令牌。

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

向 `POST /任务名` 发送 JSON 对象。正文只包含任务参数。

<!-- example http -->

```sh
# 本机默认免鉴权
curl --json '{"limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"

# 可选：开启鉴权时，改用下面这条命令
# curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"limit":5}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/cls_news_read"
```

启用鉴权时给 curl 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。先检查 `success`，成功后读取 `answer.items`，失败时查看 `metadata.error.code`。

## Python SDK

SDK 在当前 Python 进程中创建应用，无需后台服务、端口或令牌。默认读取当前目录下的 `.finance-mcp/`。在同一台机器上，可以传入 `FinanceMcpApp(workspace_dir="/absolute/path/to/.finance-mcp")` 读取同一份文件。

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

## 换成下载 K 线

把任务名换成 `binance_klines_download`，参数换成交易对和天数。以下示例会访问 Binance。

```sh
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

```sh
curl --json '{"symbol":"BTCUSDT","days":1}' "${FLOWLLM_URL:-http://127.0.0.1:8080}/binance_klines_download"
```

在上面的 MCP 或 SDK 示例中，只需替换调用和打印结果的两行。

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

下载返回行数和改写的相对路径。用[分钟线指南](klines.md)中的代码在任务执行端打开 Parquet 文件。结束示例时在启动目录运行 `finance-mcp daemon stop`。

[任务参考](tools.md) · [生成 Skill 和接入 Agent](agents.md) · [文档首页](index.md)
