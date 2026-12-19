# 服务配置、鉴权与调度

[English](../en/configuration.md)

[默认配置](../../finance_mcp/builtin/config/default.yaml)下，`finance-mcp start` 在 `127.0.0.1:8080` 提供数据服务，定时下载关闭。同一工作区切换示例前先停止服务。

工作区根目录由 `workspace_dir` 决定。`resource_dir` 是根目录下的相对路径，默认值为 `resource`。例如 `finance-mcp start workspace_dir=/data/finance resource_dir=feeds` 会将数据分别写入 `/data/finance/feeds/tushare`、`/data/finance/feeds/cls_news` 和 `/data/finance/feeds/binance_klines`。

## 启动参数和客户端地址

| 启动参数 | 默认值 | 作用 |
| --- | --- | --- |
| `service.host` | `127.0.0.1` | 监听地址。跨机器访问需配置鉴权 |
| `service.port` | `8080` | CLI、HTTP 和 MCP 共用的端口，可选 1 到 65535 |
| `workspace_dir` | `.finance-mcp/` | 相对启动目录解析，保存服务状态和数据 |
| `config` | 可省略 | 加载 YAML，例如 `config=app.yaml`。同名命令行参数优先 |
| `service.mcp.enabled` | `true` | 设为 `false` 可停用 MCP，保留 CLI 和 HTTP |
| `service.mcp.path` | `/mcp` | MCP 客户端连接路径 |
| `service.mcp.prefix` | 空 | 只给 MCP 工具名加前缀，CLI 和 HTTP 仍用原名 |
| `service.token_env` | `FLOWLLM_TOKEN` | 保存管理员 token 的环境变量名，CLI 也从该变量取值 |

例如，先停止之前的服务，再在终端 A 改用 8090 端口。

```sh
# 可选：下例只修改端口，地址和工作区使用默认值
finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp
```

终端 B 把 `FLOWLLM_URL` 设为服务根地址，不带 `/mcp` 或任务名。该变量只改变客户端连接地址。

```sh
export FLOWLLM_URL=http://127.0.0.1:8090
finance-mcp health_check
finance-mcp cls_news_read limit=5
```

MCP 地址相应变为 `http://127.0.0.1:8090/mcp`，HTTP 调用地址为 `http://127.0.0.1:8090/cls_news_read`。切回默认示例前，在启动目录执行 `finance-mcp daemon stop`，在客户端执行 `unset FLOWLLM_URL`。

## 什么时候需要 token

默认只监听本机 `http://127.0.0.1:8080`，未配置鉴权时无需 token。服务端设置 `FLOWLLM_TOKEN` 或配置角色令牌后，所有远程请求都要带有效 token，包括健康检查。CLI 从环境变量读取，HTTP 和 MCP 使用 Bearer 认证。监听非回环地址必须配置鉴权。

本机试用时，用 `openssl rand -hex 32` 生成一次随机值，分别在两个终端设置同一值。请替换下面的占位符。应用不会自动加载 `.env`，不要把令牌写进 YAML、Skill 或版本库。

**终端 A 启动服务**

```sh
# 可选：本机启用鉴权时设置。跨机器访问必须启用鉴权。
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**终端 B 验证 CLI 和 HTTP**

```sh
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp cls_news_read limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"limit":5}' http://127.0.0.1:8080/cls_news_read
```

MCP 客户端选择 Streamable HTTP，连接 `http://127.0.0.1:8080/mcp`，把同一令牌填入 Bearer Token。缺少令牌或令牌错误会返回 HTTP 401。权限受限的用户只能看到获准的工具。SDK 在进程内执行，不经过服务鉴权。

跨机器部署时可在配置令牌后运行 `finance-mcp start service.host=0.0.0.0 service.port=8080`。`0.0.0.0` 是监听地址。客户端使用能访问的主机名或 IP，建议通过 HTTPS 反向代理连接。修改令牌或配置后，用 `finance-mcp daemon stop` 停止服务再重新启动。恢复本机免鉴权模式时，在两个终端执行 `unset FLOWLLM_TOKEN` 并移除角色令牌配置。

## 选择工作区

默认工作区是启动目录下的 `.finance-mcp/`。不同目录的命令要共用数据时，每次都传入相同的绝对路径 `workspace_dir`，包括启动服务和运行 `daemon` 命令。远程客户端使用服务端的工作区。

## 定时下载

如果上一个示例还在运行，先在启动目录执行 `finance-mcp daemon stop`。

以下启动参数让服务自动更新数据。另开终端运行 `finance-mcp cls_news_read limit=5` 查询已写入的快讯。

```sh
finance-mcp start jobs.cls_news_cron.enabled=true jobs.binance_klines_cron.enabled=true
```

| 任务 | 启动时 | 后续执行 |
| --- | --- | --- |
| `cls_news_cron` | 更新一次财联社快讯 | 每 5 分钟一次 |
| `binance_klines_cron` | 更新一次 BTCUSDT | 每分钟一次 |

只需要一种数据时，保留对应开关即可。调度按 `Asia/Shanghai` 运行，每次定时触发后随机等待 0 到 5 秒，再请求和写盘。分钟线文件仍按 UTC 日期划分。

## 控制访问权限

`jobs.<任务名>.enable_serve=false` 同时隐藏该任务的 CLI、HTTP 和 MCP 入口。它不影响 SDK 或定时任务。要保留接口但禁止匿名调用，可设置 `jobs.<任务名>.requires_auth=true`。

没有配置令牌时，本机其他进程也能读取目录、调用快讯和币安任务。可以关闭两个公开下载接口，保留快讯查询和目录。

```sh
finance-mcp start jobs.cls_news_download.enable_serve=false jobs.binance_klines_download.enable_serve=false
```

另开终端执行 `finance-mcp cls_news_read limit=5`。服务地址有变时，在 CLI 客户端设置 `FLOWLLM_URL`。MCP 地址在服务根地址后加 `/mcp`。

需要认证时，启动前在服务端设置私密的 `FLOWLLM_TOKEN`。CLI 从同名变量读取令牌，HTTP 和 MCP 客户端用 Bearer 认证。变量名见 [example.env](../../example.env)。

## 给 Agent 单独的令牌

要让服务自动下载快讯，只让客户端查询，可以把下面的配置保存为 `news.yaml`。服务端在环境变量 `NEWS_TOKEN` 中设置单独的私密值，与管理员令牌区分开，令牌内容不要写进配置文件。

```yaml
jobs:
  cls_news_cron:
    enabled: true
access:
  tokens:
    NEWS_TOKEN: reader
  roles:
    reader:
      jobs:
        health_check: {}
        build_skill: {}
        help: {}
        cls_news_read: {targets: [cls_news]}
```

执行 `finance-mcp start config=news.yaml`。将读者令牌交给客户端，作为客户端的 `FLOWLLM_TOKEN`。读者可以执行 `finance-mcp health_check`、`finance-mcp help` 和 `finance-mcp build_skill`，数据任务中只能查本地快讯，传入 `consumer` 也会推进阅读进度，临时查看时请省略这个参数。

## 查看状态与停止服务

在服务启动目录执行。如果启动时用了自定义配置或工作区，命令后也要加上相同的 `config=...` 或 `workspace_dir=...`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[接入 Agent](agents.md) · [任务参考](tools.md) · [文档首页](index.md)
