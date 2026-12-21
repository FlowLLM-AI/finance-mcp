# 服务配置、鉴权与调度

[English](../en/configuration.md)

启动前先决定三件事。文件放在哪里，哪些任务可以用账号额度，谁可以发起下载。

[默认配置](../../finance_mcp/builtin/config/default.yaml)下，`finance-mcp start` 在 `127.0.0.1:8080` 提供数据服务，默认开启 19 个采集与校验任务。同一工作区切换示例前先停止服务。

在远程机器上运行服务请看[免密 SSH 部署与维护](maintenance.md)。

工作区根目录由 `workspace_dir` 决定。`resource_dir` 是根目录下的相对路径，默认值为 `resource`。例如 `finance-mcp start workspace_dir=/data/finance resource_dir=feeds` 会将数据分别写入 `/data/finance/feeds/tushare`、`/data/finance/feeds/news` 和 `/data/finance/feeds/market`。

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
finance-mcp news_read source=cls limit=5
```

MCP 地址相应变为 `http://127.0.0.1:8090/mcp`，HTTP 调用地址为 `http://127.0.0.1:8090/news_read`。切回默认示例前，在启动目录执行 `finance-mcp daemon stop`，在客户端执行 `unset FLOWLLM_URL`。

## 什么时候需要 token

默认只监听本机 `http://127.0.0.1:8080`，未配置鉴权时仅开放允许匿名调用的任务。服务端设置 `FLOWLLM_TOKEN` 或配置角色令牌后，所有远程请求都要带有效 token，包括健康检查。CLI 从环境变量读取，HTTP 和 MCP 使用 Bearer 认证。监听非回环地址必须配置鉴权。

本机试用时，用 `openssl rand -hex 32` 生成一次随机值，分别在两个终端设置同一值。请替换下面的占位符。FlowLLM 0.4.5 起默认读取当前目录或向上五层内最近的 `.env`。不要把令牌写进 YAML、Skill 或版本库。

**终端 A 启动服务**

```sh
# 可选：本机启用鉴权时设置。跨机器访问必须启用鉴权。
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**终端 B 验证 CLI 和 HTTP**

```sh
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"source":"cls","limit":5}' http://127.0.0.1:8080/news_read
```

MCP 客户端选择 Streamable HTTP，连接 `http://127.0.0.1:8080/mcp`，把同一令牌填入 Bearer Token。缺少令牌或令牌错误会返回 HTTP 401。权限受限的用户只能看到获准的工具。SDK 在进程内执行，不经过服务鉴权。

跨机器部署时可在配置令牌后运行 `finance-mcp start service.host=0.0.0.0 service.port=8080`。`0.0.0.0` 是监听地址。客户端使用能访问的主机名或 IP，建议通过 HTTPS 反向代理连接。修改令牌或配置后，用 `finance-mcp daemon stop` 停止服务再重新启动。恢复本机免鉴权模式时，在两个终端执行 `unset FLOWLLM_TOKEN` 并移除角色令牌配置。

## 选择工作区

默认工作区是启动目录下的 `.finance-mcp/`。不同目录的命令要共用数据时，每次都传入相同的绝对路径 `workspace_dir`，包括启动服务和运行 `daemon` 命令。远程客户端使用服务端的工作区。

## 升级已有任务

同步更新客户端调用、角色授权和定时配置中的任务名。远程下载现在需要鉴权。

| 原任务 | 新任务 | 选择范围 |
| --- | --- | --- |
| `cls_news_download` | `news_download` | `sources=["cls"]` |
| `cls_news_read` | `news_read` | `source=cls` |
| `binance_klines_download` | `market_download` | `datasets=["binance_1min"]`，可指定 `symbols=["BTCUSDT"]` |
| `cls_news_cron` | `news_poll_cron` | 默认轮询多个新闻来源 |
| `binance_klines_cron` | `market_minutes_cron` | 默认采集 BTCUSDT |

新任务使用 `resource/news/` 和 `resource/market/`。原财联社和币安文件保留在旧目录，不会自动迁移。请按需补采历史数据，并从新目录重新建立阅读进度。

使用 FlowLLM 0.4.5 及以上版本时，可将 `GOLD_API_KEY` 和 `TUSHARE_TOKEN` 写入可信启动目录下的私有 `.env`。终端已导出的值优先。修改文件后执行 `finance-mcp daemon restart request_key=rotate-1`，每次新的重启换一个请求键。通过 `finance-mcp market_catalog` 检查 `metals_daily.enabled`。是否有权限仍以上游实际响应为准。

## 定时下载

![北京时间更新计划](../figure/schedules.svg)

如果上一个示例还在运行，先在启动目录执行 `finance-mcp daemon stop`。

启动时，以下 6 个任务会立即尝试采集或校验。另有 [13 个 Tushare 任务](tushare/schedule.md)按计划时点运行，设置 `TUSHARE_TOKEN` 后会使用账号额度。缺少令牌时跳过并返回 `metadata.skipped=missing_tushare_token`。以下示例只关闭金银快照，其他任务照常运行。

```sh
finance-mcp start jobs.market_spot_cron.enabled=false
```

| 任务 | 启动时 | 后续执行 |
| --- | --- | --- |
| `news_poll_cron` | cls, fed, ecb, hkma, chinanews, coindesk, nbs | `*/5 * * * *` |
| `news_calendar_cron` | nbs_calendar, fomc_calendar | `5 6 * * *` |
| `market_minutes_cron` | binance_1min | `* * * * *` |
| `market_daily_cron` | binance_daily, wti_daily, metals_daily | `5 0,8,20 * * *` |
| `market_check_cron` | BTC 校验和补缺 | `10 8 * * *` |
| `market_spot_cron` | metals_spot | `*/5 * * * *` |

按北京时间调度。[新闻](news.md)按来源分频轮询，[行情](klines.md)分时段更新日线。金银快照默认开启，日线需设置 `GOLD_API_KEY`。设置 `FINANCE_METALS_ENABLED=0` 可关闭两者。

[检查工作区文件与待补区间](workspace.md)

## 控制访问权限

`jobs.<任务名>.enable_serve=false` 同时隐藏该任务的 CLI、HTTP 和 MCP 入口。它不影响 SDK 或定时任务。要保留接口但禁止匿名调用，可设置 `jobs.<任务名>.requires_auth=true`。

默认配置下，本机匿名客户端可查三类目录，读取新闻和普通行情，检查普通行情覆盖情况。通过服务下载、获取实时报价或调用 `tushare_read` 和 `tushare_coverage` 都需鉴权。以下命令可对所有客户端隐藏下载入口。

```sh
finance-mcp start jobs.news_download.enable_serve=false jobs.market_download.enable_serve=false
```

另开终端执行 `finance-mcp news_read source=cls limit=5`。服务地址有变时，在 CLI 客户端设置 `FLOWLLM_URL`。MCP 地址在服务根地址后加 `/mcp`。

需要认证时，启动前在服务端设置私密的 `FLOWLLM_TOKEN`。CLI 从同名变量读取令牌，HTTP 和 MCP 客户端用 Bearer 认证。变量名见 [example.env](../../example.env)。

## 给 Agent 单独的令牌

要让服务自动下载快讯，只让客户端查询，可以把下面的配置保存为 `news.yaml`。服务端在环境变量 `NEWS_TOKEN` 中设置单独的私密值，与管理员令牌区分开，令牌内容不要写进配置文件。

```yaml
jobs:
  news_poll_cron:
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
        news_read: {targets: [cls]}
```

执行 `finance-mcp start config=news.yaml`。将读者令牌交给客户端，作为客户端的 `FLOWLLM_TOKEN`。读者可以执行 `finance-mcp health_check`、`finance-mcp help` 和 `finance-mcp build_skill`，数据任务中只能查本地快讯，传入 `consumer` 也会推进阅读进度，临时查看时请省略这个参数。

## 查看状态与停止服务

在服务启动目录执行。如果启动时用了自定义配置或工作区，命令后也要加上相同的 `config=...` 或 `workspace_dir=...`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[接入 Agent](agents.md) · [任务参考](tools.md) · [文档首页](index.md)
