# Service settings, authentication and schedules

[中文](../zh/configuration.md)

Decide where files belong, which jobs may spend provider quota and who may call them. Check these settings before the first service start.

By [default](../../finance_mcp/builtin/config/default.yaml), `finance-mcp start` serves data jobs on `127.0.0.1:8080`. All 19 collection and verification schedules are on by default. Stop the service before switching examples in the same workspace.

For a remote server, see [SSH deployment and maintenance](maintenance.md).

Set `workspace_dir` to the workspace root and `resource_dir` to a relative path under it (default `resource`). For example, `finance-mcp start workspace_dir=/data/finance resource_dir=feeds` puts `market/`, `news/` and `tushare/` under `/data/finance/feeds/`.

## Startup options and client addresses

| Startup option | Default | Purpose |
| --- | --- | --- |
| `service.host` | `127.0.0.1` | Listener address. Access from another machine requires authentication |
| `service.port` | `8080` | Port shared by CLI, HTTP and MCP, from 1 to 65535 |
| `workspace_dir` | `.finance-mcp/` | Service state and data, relative to the launch directory |
| `config` | Optional | Load YAML with `config=app.yaml`. Command-line overrides take precedence |
| `service.mcp.enabled` | `true` | Set to `false` to disable MCP while retaining CLI and HTTP |
| `service.mcp.path` | `/mcp` | Path for MCP clients |
| `service.mcp.prefix` | Empty | Prefix MCP tools only. CLI and HTTP keep the original name |
| `service.token_env` | `FLOWLLM_TOKEN` | Name of the environment variable holding the administrator token. The CLI reads this variable too |

For example, stop the previous service and use port 8090 in terminal A.

```sh
# Optional overrides. This example changes only the port.
finance-mcp start service.host=127.0.0.1 service.port=8090 workspace_dir=.finance-mcp
```

In terminal B, set `FLOWLLM_URL` to the service root without `/mcp` or a job name. This changes the client destination only.

```sh
export FLOWLLM_URL=http://127.0.0.1:8090
finance-mcp health_check
finance-mcp news_read source=cls limit=5
```

MCP now connects to `http://127.0.0.1:8090/mcp`. Send HTTP requests to `http://127.0.0.1:8090/news_read`. Before returning to the defaults, run `finance-mcp daemon stop` from the launch directory and `unset FLOWLLM_URL` on the client.

## When a token is required

The default listener is `http://127.0.0.1:8080` on this machine. Without authentication, the service exposes only jobs that allow anonymous access. Set `FLOWLLM_TOKEN` on the server or configure role tokens. Then every remote request, including health checks, needs a valid token. The CLI reads it from the environment. HTTP and MCP use Bearer authentication. Binding to a non-loopback address requires authentication.

For a local test, generate one value with `openssl rand -hex 32` and use that same value in both terminals. Replace the placeholders below. FlowLLM 0.4.5+ automatically reads the nearest `.env` in the current directory or up to five parents. Keep tokens out of YAML, skills and Git.

**Terminal A starts the service**

```sh
# Optional on loopback. Authentication is required for non-loopback listeners.
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**Terminal B verifies CLI and HTTP**

```sh
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"source":"cls","limit":5}' http://127.0.0.1:8080/news_read
```

In your MCP client, select Streamable HTTP, connect to `http://127.0.0.1:8080/mcp` and supply the same Bearer token. A missing or invalid token returns HTTP 401. Restricted users see only authorized tools. The embedded SDK runs outside service authentication.

For other machines, configure credentials before running `finance-mcp start service.host=0.0.0.0 service.port=8080`. Clients use a reachable hostname or IP, preferably through an HTTPS reverse proxy. The wildcard address is for binding only. After changing credentials or configuration, run `finance-mcp daemon stop` and start again. To restore anonymous local access, run `unset FLOWLLM_TOKEN` in both terminals and remove role token mappings.

## Choose a workspace

The default is `.finance-mcp/` under the launch directory. To share local files across commands, pass the same absolute `workspace_dir` each time, including when starting a server or using `daemon`. Remote clients always use the server’s workspace.

## Upgrading existing jobs

Update client calls, role grants and schedule settings. Remote downloads now require authentication.

| Previous job | Current job | Selection |
| --- | --- | --- |
| `cls_news_download` | `news_download` | `sources=["cls"]` |
| `cls_news_read` | `news_read` | `source=cls` |
| `binance_klines_download` | `market_download` | `datasets=["binance_1min"]`, optionally `symbols=["BTCUSDT"]` |
| `cls_news_cron` | `news_poll_cron` | Polls multiple news sources by default |
| `binance_klines_cron` | `market_minutes_cron` | Defaults to BTCUSDT |

The new jobs use `resource/news/` and `resource/market/`. Existing CLS and Binance archives stay in place. Download the history you need into the new layout and start fresh reader cursors. Old reader positions do not carry over.

With FlowLLM 0.4.5+, you can put `GOLD_API_KEY` and `TUSHARE_TOKEN` in a private `.env` in the trusted launch directory. Exported values take priority. After editing the file, run `finance-mcp daemon restart request_key=rotate-1` with a new key per restart. Check `finance-mcp market_catalog` for `metals_daily.enabled`. A configured key still needs upstream authorization.

## Schedule downloads

![Scheduled updates in Shanghai time](../figure/schedules.svg)

If the previous example is still running, first run `finance-mcp daemon stop` from the launch directory.

The six jobs below also run at startup. The [13 Tushare jobs](tushare/schedule.md) run at scheduled times and use account quota when `TUSHARE_TOKEN` is set. Without it they skip with `metadata.skipped=missing_tushare_token`. This example disables only metal snapshots.

```sh
finance-mcp start jobs.market_spot_cron.enabled=false
```

| Job | At startup | Scheduled runs |
| --- | --- | --- |
| `news_poll_cron` | cls, fed, ecb, hkma, chinanews, coindesk, nbs | `*/5 * * * *` |
| `news_calendar_cron` | nbs_calendar, fomc_calendar | `5 6 * * *` |
| `market_minutes_cron` | binance_1min | `* * * * *` |
| `market_daily_cron` | binance_daily, wti_daily, metals_daily | `5 0,8,20 * * *` |
| `market_check_cron` | BTC checks and repairs | `10 8 * * *` |
| `market_spot_cron` | metals_spot | `*/5 * * * *` |

Schedules use Shanghai time. [News feeds](news.md) have individual polling intervals. [Market data](klines.md) uses separate daily windows. Metal snapshots run by default. Daily bars require `GOLD_API_KEY`. Set `FINANCE_METALS_ENABLED=0` to disable both.

[Inspect workspace files and retry gaps](workspace.md)

## Control access

Set `jobs.<job>.enable_serve=false` to hide a job from the remote CLI, HTTP and MCP. The SDK and scheduler are unaffected. Use `jobs.<job>.requires_auth=true` to exclude it from anonymous access.

By default, anonymous loopback clients can browse all three catalogs, read news and market archives and check market coverage. Downloads, live quotes, `tushare_read` and `tushare_coverage` through the service require authentication. To hide the download jobs from all clients, run the following command.

```sh
finance-mcp start jobs.news_download.enable_serve=false jobs.market_download.enable_serve=false
```

Run `finance-mcp news_read source=cls limit=5` in another terminal. For a different address, set `FLOWLLM_URL` on the CLI client. Append `/mcp` to the base URL for MCP.

To require authentication, set a private `FLOWLLM_TOKEN` on the server before startup. The CLI reads the same variable. HTTP and MCP clients use the token as a bearer credential. See [example.env](../../example.env).

## Give an agent a separate token

For a service that downloads news and lets a client query it, save this as `news.yaml`. Set `NEWS_TOKEN` in the server environment to a private value distinct from the administrator token. Keep secrets out of the file.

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

Start with `finance-mcp start config=news.yaml`. Give the client the reader token as its `FLOWLLM_TOKEN`. The reader can call `finance-mcp health_check`, `finance-mcp help` and `finance-mcp build_skill`. Of the data jobs, it can only read saved news and can advance a cursor if it sends `consumer`. Omit that field for previews.

## Check or stop the service

Run these from the launch directory. If you started with a custom configuration or workspace, append the same `config=...` or `workspace_dir=...`.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[Connect an agent](agents.md) · [Job reference](tools.md) · [Documentation](index.md)
