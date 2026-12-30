# 快速开始

[English](../en/quickstart.md)

先查有哪些数据源，再读最近 5 条已保存的财联社快讯。在 Linux 或 macOS 上打开两个终端，激活同一个 Python 3.11+ 环境。

## 1. 选择一种安装方式

两种安装方式都提供 `finance-mcp` 命令，可以查询新闻、市场行情和 Tushare 数据。源码将这三类数据组织在同一个 [finance 插件](../../finance_mcp/plugins/finance/plugin.yaml)中。

### 从 PyPI 安装

<!-- example setup -->

```sh
pip install finance-mcp
```

### 从源码安装

<!-- example source -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install .
```

可编辑安装见[贡献指南](../../CONTRIBUTING_ZH.md)。不启动服务、不使用上游账号也能[回放一条模拟快讯](replay.md)。

## 2. 在终端 A 启动服务，保持运行

下方的默认启动命令会开启 19 个定时任务，联网采集并写入 `.finance-mcp/`，也可能消耗账号额度。请先[核对密钥和采集计划](configuration.md)。

- 只看目录，直接运行 `finance-mcp run news_catalog` 即可。
- 只查现有快讯，运行 `finance-mcp run news_read source=cls limit=5` 即可，无需启动服务。
- 需要自动采集，在终端 A 执行下方命令。

<!-- example start -->

```sh
finance-mcp start
```

## 3. 在终端 B 查询来源

<!-- example run -->

```sh
finance-mcp news_catalog --json
```

`answer.cls.history: true` 表示该来源支持历史下载。看 `last_success` 判断最近一次成功采集的时间，`latest` 则记录采集到的最新发布时间。刚启动的服务可能还在执行首次采集。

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

8080 被占用时，在终端 A 选好的启动命令末尾加 `service.port=8090`，在终端 B 设置 `export FINANCE_MCP_URL=http://127.0.0.1:8090`。缺少快讯时，[先排查空结果](troubleshooting.md)。在启动目录执行 `finance-mcp daemon stop` 停止本次服务。恢复默认地址前执行 `unset FINANCE_MCP_URL`。

[接入 Agent](agents.md) · [对照 CLI、MCP、HTTP 和 Python](api.md) · [排查数据缺口](downloads.md)
