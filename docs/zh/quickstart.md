# 快速开始

[English](../en/quickstart.md)

在 Linux 或 macOS 上使用 Python 3.11 及以上版本。两个终端使用同一个 Python 环境。

**1. 从源码安装**

<!-- example setup -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install -e .
```

**2. 终端 A 启动服务，保持运行**

<!-- example start -->

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# 可选：本机默认免鉴权。启用鉴权时取消下一行注释并替换令牌
# export FLOWLLM_TOKEN="<your-private-token>"

# 地址和端口均可选。使用默认值时可简写为 finance-mcp start
finance-mcp start service.host=127.0.0.1 service.port=8080
```

三个数据任务默认都能通过服务调用。启动时不会自动下载数据。

**只在本机使用时，默认无需 token。** 服务端设置 `FLOWLLM_TOKEN` 或配置角色令牌后，每次远程调用都必须带有效 token，包括健康检查。CLI 自动读取环境变量，HTTP 和 MCP 使用 `Authorization: Bearer <token>`。监听非回环地址必须启用鉴权。

**3. 终端 B 检查服务并调用**

<!-- example run -->

```sh
# 可选：改了地址或端口时，填服务根地址
# export FLOWLLM_URL="http://127.0.0.1:8080"
# 仅在服务启用鉴权时必填，使用服务端认可的令牌
# export FLOWLLM_TOKEN="<your-private-token>"

finance-mcp health_check
finance-mcp cls_news_read limit=5
```

确认 `answer.ready` 为 `true`。第二条读取最近 5 条已保存的快讯。新工作区返回空列表，整个检查无需访问数据源。

成功响应节选 · [返回字段](tools.md)

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "cls_news_read" }
}
```

## 四种接入方式

| 方式 | 调用 `cls_news_read` |
| --- | --- |
| CLI | `finance-mcp cls_news_read limit=5` |
| MCP | 用 Streamable HTTP 连接 `http://127.0.0.1:8080/mcp`，调用 `cls_news_read`，参数为 `{"limit":5}` |
| HTTP | `curl --json '{"limit":5}' http://127.0.0.1:8080/cls_news_read` |
| Python SDK | 在 `async with FinanceMcpApp() as app` 中执行 `await app.call("cls_news_read", limit=5)`，进程内运行，无需启动服务或提供 token |

[查看四种方式的完整代码](api.md) · [启动参数与鉴权示例](configuration.md)

也可以用 `finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp` 指定地址、端口和工作区。换到 8090 端口后，在客户端执行 `export FLOWLLM_URL=http://127.0.0.1:8090`，并将 MCP 和 HTTP 地址中的端口一起改为 8090。

## 下载快讯和分钟线

服务能访问数据源后，在终端 B 执行。

```sh
finance-mcp cls_news_download
finance-mcp cls_news_read limit=5
finance-mcp binance_klines_download symbol=BTCUSDT days=1
```

快讯正文在 `answer.items` 中。K 线下载返回行数和本次改写的文件路径，价格保存在**服务端**的 `.finance-mcp/resource/binance_klines/BTCUSDT/` 下。

## 核对结果

1. 先看 `success` 是否为 `true`。失败时用 `metadata.error.code` 查[任务参考](tools.md)。
2. 完整的 24 小时有 1,440 根分钟线，`answer.rows` 也会统计本地已有的分钟。
3. 到 `.finance-mcp/resource/binance_klines/BTCUSDT/` 下查找 `answer.files` 列出的路径。跨过 UTC 零点时可能写两个文件，内容没变时列表可以为空。

在服务端的启动目录运行下面的 Python 代码，查看最新文件里的最后三根 K 线。

```python
from pathlib import Path

import pandas as pd

root = Path(".finance-mcp/resource/binance_klines/BTCUSDT")
latest = max(root.glob("*/*/*.parquet"))
print(pd.read_parquet(latest, columns=["open_time", "close"]).tail(3))
```

## 生成 Skill，接入 Agent

保持服务运行，在终端 B 执行以下命令。将生成的 `finance-mcp/` 目录放入 Agent 的技能目录，并为它配置 CLI 或 MCP 访问权限。

<!-- example skill -->

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> 下载最新的财联社快讯，摘要最近 5 条，附上发布时间和原文链接。保留我的阅读进度。

生成的指南列出当前身份可用的命令和对应的 MCP 工具。需要了解数据修订、阅读进度和跨日读取时，参阅[内置 Skill 与使用经验](agents.md)。保留阅读进度时应省略 `consumer`。

## 查看状态与停止

在服务启动目录执行。自定义工作区时加上相同的 `workspace_dir=…`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

只想在本地执行一次时，运行 `finance-mcp start job=cls_news_read limit=5`。`start job=…` 会在当前进程执行后退出，不连接已运行的服务。

[四种接入方式](api.md) · [生成 Skill](agents.md) · [文档首页](index.md)
