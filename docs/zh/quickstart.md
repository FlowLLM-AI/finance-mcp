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

## Docker

在仓库根目录使用 Docker Compose。可以查询目录和已保存的记录，默认关闭定时下载。首次启动时存档为空。

```sh
export FINANCE_MCP_TOKEN="$(openssl rand -hex 32)"
docker compose up --build --wait
docker compose exec finance-mcp finance-mcp news_catalog
```

命名卷中的 `/app/.finance-mcp` 与宿主机的存档分开。服务令牌可调用全部公开作业。手动下载作业保持私有。要开启[自动采集](configuration.md)，先对照 [example.env](../../example.env) 检查数据源凭据与额度，再在 `.env` 中设置 `FINANCE_MCP_COLLECT=1` 并重新运行 `docker compose up --wait`。将值改回 `0` 并重复该命令即可暂停定时采集。容器外的 `finance-mcp start` 仍默认开启定时采集。

[docker-compose.yml](../../docker-compose.yml) 只向本机开放 `127.0.0.1:8080`。端口占用时，在 `.env` 中调整 `FINANCE_MCP_PUBLISHED_PORT`。从宿主机访问时，`FINANCE_MCP_URL` 应使用映射后的端口，客户端和服务端使用同一个 `FINANCE_MCP_TOKEN`。在原终端运行 `docker compose down` 停止服务并保留数据。
