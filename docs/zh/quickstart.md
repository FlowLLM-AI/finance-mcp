# 快速开始

[English](../en/quickstart.md)

先查有哪些数据源，再读最近 5 条已保存的财联社快讯。在 Linux 或 macOS 上打开两个终端，激活同一个 Python 3.11+ 环境。

## 1. 选择一种安装方式

在 Linux 或 macOS 上使用 Python 3.11 及以上版本。下面两种方式任选一种，都会安装新闻、行情与 Tushare 三个插件，以及 `reme-ai[core]>=0.5.0,<0.6`。

### 从 PyPI 安装

<!-- example setup -->

```sh
python -m pip install finance-mcp
```

### 从源码安装

<!-- example source -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
python -m pip install .
```

可编辑安装见[贡献指南](../../CONTRIBUTING_ZH.md)。不启动服务、不使用上游账号也能[回放一条模拟快讯](replay.md)。

## 2. 在终端 A 启动服务，保持运行

服务默认开启 19 个定时任务，启动后会联网、写入 `.finance-mcp/`，也可能消耗账号额度。请先[核对密钥并选择插件](configuration.md)。只想离线查看目录时，运行 `finance-mcp run news_catalog` 即可，不必继续启动服务。

<!-- example start -->

```sh
finance-mcp start
```

## 3. 在终端 B 查询来源

<!-- example run -->

```sh
finance-mcp news_catalog --json
```

`answer.cls.history: true` 表示财联社支持历史下载。是否已经成功采集，要看 `answer.cls.last_success`。

接着从本地存档读最多五条快讯。

<!-- example snapshot -->

```sh
finance-mcp news_read source=cls limit=5
```

CLI 默认只输出结果。`items` 为空表示当前还没有符合条件的快讯。此次读取不会改变订阅进度。加 `--json` 可以查看完整响应。以下是空工作区的响应节选。

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "news_read" }
}
```

客户端连不上时，检查终端 A 和[服务地址](configuration.md)。如果 8080 被占用，请同时调整两个终端的端口。快讯缺失时，[核对采集窗口](news.md)。结束后，在启动目录运行 `finance-mcp daemon stop` 停止服务。

[接入 Agent](agents.md) · [对照 CLI、MCP、HTTP 和 Python](api.md) · [排查数据缺口](downloads.md) · [文档首页](index.md)

[为什么查不到结果？](troubleshooting.md) · [离线回放修订](replay.md)
