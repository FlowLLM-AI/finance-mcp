# 服务配置、鉴权与调度

[English](../en/configuration.md)

启动前先决定三件事。文件放在哪里，哪些任务可以用账号额度，谁可以发起下载。

[默认配置](../../finance_mcp/builtin/config/default.yaml)下，`finance-mcp start` 在 `127.0.0.1:8080` 提供数据服务，默认开启 19 个采集与校验任务。同一工作区切换示例前先停止服务。

在远程机器上运行服务请看[免密 SSH 部署与维护](maintenance.md)。

| 配置项 | 放在哪里 | 控制什么 |
| --- | --- | --- |
| `FINANCE_MCP_URL` | CLI 客户端 | 服务根地址，省略 `/jobs` 和 `/mcp` |
| `FINANCE_MCP_TOKEN` | 服务端与获授权的客户端 | 访问服务及其任务的权限 |
| `TUSHARE_TOKEN`、`GOLD_API_KEY` | 实际采集数据的进程 | 访问对应上游数据源的权限 |

## 选择够用的权限

| 需求 | 配置方式 | 结果 |
| --- | --- | --- |
| 离线看目录 | `finance-mcp run news_catalog` | 读取当前目录的工作区，不启动调度 |
| 只提供已保存的快讯 | 按下面命令只选新闻插件，关闭它的两个定时任务 | 可以读取原有快讯，不访问数据源 |
| 补一个数据集 | [单次本机下载](downloads.md) | 无需对共享服务开放下载任务 |

```sh
finance-mcp start 'plugins=["finance-news"]' \
  schedules.finance-news.news_poll_cron.enabled=false \
  schedules.finance-news.news_calendar_cron.enabled=false
```

## 启动参数和客户端地址

| 启动参数 | 默认值 | 作用 |
| --- | --- | --- |
| `service.host` | `127.0.0.1` | 监听地址。跨机器访问需配置鉴权 |
| `service.port` | `8080` | CLI、HTTP 和 MCP 共用的端口，可选 1 到 65535 |
| `workspace.root` | `.finance-mcp/` | 相对启动目录解析，保存服务状态和数据 |
| `config` | `default` | `config=app.yaml` 加载指定文件，`config=default,app.yaml` 在默认配置上叠加文件 |
| `service.mcp.enabled` | `true` | 设为 `false` 可停用 MCP，保留 CLI 和 HTTP |
| `service.mcp.path` | `/mcp` | MCP 客户端连接路径 |
| `service.mcp.prefix` | 空 | 只给 MCP 工具名加前缀，CLI 和 HTTP 仍用原名 |
| `service.token_env` | `FINANCE_MCP_TOKEN` | 服务端读取令牌的环境变量名。部署文件若改用其他变量，远程 CLI 仍需在 `FINANCE_MCP_TOKEN` 中设置相同的值 |

例如，先停止之前的服务，再在终端 A 改用 8090 端口。

```sh
# Optional overrides. This example changes only the port.
finance-mcp start service.host=127.0.0.1 service.port=8090 workspace.root=.finance-mcp
```

终端 B 把 `FINANCE_MCP_URL` 设为服务根地址，不带 `/mcp` 或任务名。该变量只改变客户端连接地址。

```sh
export FINANCE_MCP_URL=http://127.0.0.1:8090
finance-mcp health_check
finance-mcp news_read source=cls limit=5
```

MCP 地址相应变为 `http://127.0.0.1:8090/mcp`，HTTP 调用地址为 `http://127.0.0.1:8090/jobs/news_read`。切回默认示例前，在启动目录执行 `finance-mcp daemon stop`，在客户端执行 `unset FINANCE_MCP_URL`。

## 什么时候需要 token

直接运行 `finance-mcp start` 时默认仅监听本机，未设置令牌时本机客户端可直接调用公开任务。[SSH 部署脚本](maintenance.md)始终要求在远端私有 `.env` 中设置令牌。设置服务端选定的令牌变量（默认 `FINANCE_MCP_TOKEN`）后，所有远程调用都必须提供同一令牌，包括健康检查。监听非回环地址前请设置鉴权。

用 `openssl rand -hex 32` 生成一个私有值，在两个终端使用同一个值。CLI 读取启动目录中的 `.env`，已导出的环境变量优先，显式指定的 `--env-file` 优先级最高。不要把令牌写入 YAML、Skill 或版本库。

**终端 A 启动服务**

```sh
# Optional on loopback. Authentication is required for non-loopback listeners.
export FINANCE_MCP_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**终端 B 验证 CLI 和 HTTP**

```sh
export FINANCE_MCP_TOKEN="<same-private-token>"
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"source":"cls","limit":5}' http://127.0.0.1:8080/jobs/news_read
```

MCP 客户端选择 Streamable HTTP，连接 `http://127.0.0.1:8080/mcp`，把同一令牌填入 Bearer Token。缺少令牌或令牌错误会返回 HTTP 401。SDK 在进程内执行，不经过服务鉴权。

跨机器部署时可在配置令牌后运行 `finance-mcp start service.host=0.0.0.0 service.port=8080`。`0.0.0.0` 是监听地址。客户端使用能访问的主机名或 IP，建议通过 HTTPS 反向代理连接。修改令牌或配置后，用 `finance-mcp daemon stop` 停止服务再重新启动。要恢复本机免鉴权模式，请从两个终端和启动目录的 `.env` 中移除令牌，再重新启动仅监听本机的服务。

## 选择工作区

默认工作区是启动目录下的 `.finance-mcp/`。不同目录的命令要共用数据时，每次都传入相同的绝对路径 `workspace.root`，包括启动服务和运行 `daemon` 命令。远程客户端使用服务端的工作区。

工作区根目录由 `workspace.root` 决定。`workspace.resource_dir` 是根目录下的相对路径，默认值为 `resource`。例如 `finance-mcp start workspace.root=/data/finance workspace.resource_dir=feeds` 会将数据分别写入 `/data/finance/feeds/tushare`、`/data/finance/feeds/news` 和 `/data/finance/feeds/market`。

如果想把数据和服务状态分开，可以保存为 `app.yaml`，运行 `finance-mcp config check config=app.yaml`。`workspace.root` 和显式的 `workspace.state_root` 相对启动目录解析。使用默认值时省略字段或填 `null`，空字符串会报错。下面的配置把行情写入 `finance/feeds/tushare`，日志写入 `run/logs/local`。守护进程命令也要带上同一份配置。

```yaml
extends: default
workspace:
  root: ./finance
  resource_dir: feeds
  state_root: ./run
  instance: local
components:
  tushare:
    finance-tushare.default:
      settings:
        index_codes:
          a_index:
            - 000300.SH
```

`workspace` 管理共享目录。这里用组件全名 `finance-tushare.default` 修改指数列表，列表会整体替换。要换已注册的实现，设置同一实例的 `backend`，选项放在 `settings`，依赖的组件实例放在 `refs`。

## 配置上游密钥

在实际采集数据的进程中配置上游凭据。服务读取启动目录下的私有 `.env` 和启动终端的环境变量。本地 `run` 使用自己的环境，SDK 直接读取当前进程的环境变量。

| 变量 | 未设置时的行为 |
| --- | --- |
| `GOLD_API_KEY` | 不采集金银日线。用 `finance-mcp market_catalog` 查看 `metals_daily.enabled` |
| `FINANCE_METALS_ENABLED` | 默认采集现货快照。设置为 `0` 可同时关闭现货和金银日线 |
| `TUSHARE_TOKEN` | 定时任务跳过 Tushare 采集，已有本地文件仍可读取 |
| `TUSHARE_RPM` | 同一令牌和资源目录共享每分钟 300 次的额度。请按[账号配额](tushare/limits.md)调整 |
| `TUSHARE_BASE_URL` | 默认请求 `https://api.tushare.pro`。改用其他地址时，上游令牌也会发送到该地址，请仅使用可信地址 |

重启工作进程会沿用守护进程的环境。修改环境文件或终端变量后，先执行 `finance-mcp daemon stop` 再启动服务。使用 SSH 管理的部署请执行 [`manage.sh restart`](maintenance.md)。

## 定时下载

![北京时间更新计划](../figure/schedules.svg)

如果上一个示例还在运行，先在启动目录执行 `finance-mcp daemon stop`。

启动时，以下 6 个任务会立即尝试采集或校验。另有 [13 个 Tushare 任务](tushare/schedule.md)按计划时点运行，设置 `TUSHARE_TOKEN` 后会使用账号额度。缺少令牌时跳过并返回 `metadata.skipped=missing_tushare_token`。以下示例只启动新闻和行情插件。

```sh
finance-mcp start 'plugins=["finance-news","finance-market"]'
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

## 选择插件和公开的任务

[默认配置](../../finance_mcp/builtin/config/default.yaml)选择三个独立插件。安装、预检、`run` 和默认的进程内 SDK 都不会启动定时采集。启动服务时才会运行启用的时间表。

| 插件 | 默认开放 | 任务数 | 时间表数 |
| --- | --- | --- | --- |
| [finance-news](../../finance_mcp/plugins/news/plugin.yaml) | `news_catalog`、`news_read`、`news_read_changes` | 6 | 2 |
| [finance-market](../../finance_mcp/plugins/market/plugin.yaml) | `market_catalog`、`market_read`、`market_coverage` | 10 | 4 |
| [finance-tushare](../../finance_mcp/plugins/tushare/plugin.yaml) | `tushare_catalog` | 18 | 13 |

加上 `version`、`help` 和 `health_check`，默认共开放 10 个任务。CLI 的 `plugins` 整体替换插件列表。多份 YAML 中的列表按顺序合并去重。要在 YAML 中只启用新闻，直接写 `plugins: [finance-news]`，去掉 `extends: default`。仅启用新闻时开放 6 个，传入空列表时仅开放 3 个系统任务。

```sh
finance-mcp plugin list
finance-mcp config check 'plugins=["finance-news"]'
finance-mcp run 'plugins=[]' help
finance-mcp start 'plugins=["finance-news"]'
```

用完整任务名设置 `expose: true`，即可通过本地 `run`、远程 CLI、HTTP 和 MCP 调用。持有有效服务令牌即可调用所有公开任务。令牌无法开放隐藏任务或授予上游数据权限。隐藏任务仍能由内部 SDK 和调度器执行。把下面的示例保存为 `app.yaml`，即可开放手动下载新闻，跳过启动时的新闻轮询，同时关闭日历采集。

```yaml
extends:
  - default
jobs:
  finance-news.news_download:
    expose: true
schedules:
  finance-news.news_poll_cron:
    on_start: false
  finance-news.news_calendar_cron:
    enabled: false
```

```sh
finance-mcp config check config=app.yaml
finance-mcp start config=app.yaml
```

`on_start: true` 表示启动时执行一次当前任务。填写 `market_daily_init` 这样的名称可指定独立启动任务。要试用手动操作示例，请把[运维配置示例](../examples/operations.yaml)另存为 `operations.yaml`，只保留需要的任务。本地可执行 `finance-mcp run config=operations.yaml news_download 'sources=["cls"]'`。提供远程调用时，先设置 `FINANCE_MCP_TOKEN`，再执行 `finance-mcp start config=operations.yaml`。消耗配额前可用 `finance-mcp help` 核对开放的命令。

## 查看状态与停止服务

在启动目录执行，带上启动时的配置文件和额外指定的 `workspace.root`、`workspace.state_root`、`workspace.instance`。例如上面的配置用 `finance-mcp daemon status config=app.yaml` 查询。使用默认配置时可以直接执行下面的命令。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[接入 Agent](agents.md) · [任务参考](tools.md) · [文档首页](index.md)
