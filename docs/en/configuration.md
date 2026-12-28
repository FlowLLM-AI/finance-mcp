# Service settings, authentication and schedules

[中文](../zh/configuration.md)

Decide where files belong, which jobs may spend provider quota and who may call them. Check these settings before the first service start.

By [default](../../finance_mcp/builtin/config/default.yaml), `finance-mcp start` serves data jobs on `127.0.0.1:8080`. All 19 collection and verification schedules are on by default. Stop the service before switching examples in the same workspace.

For a remote server, see [SSH deployment and maintenance](maintenance.md).

| Setting | Where it belongs | What it controls |
| --- | --- | --- |
| `FINANCE_MCP_URL` | CLI client | Service root, without `/jobs` or `/mcp` |
| `FINANCE_MCP_TOKEN` | Service and authorized client | Access to the service and its jobs |
| `TUSHARE_TOKEN`, `GOLD_API_KEY` | Process collecting data | Requests to the respective upstream provider |

## Pick the smallest access scope

| Need | Configuration | Consequence |
| --- | --- | --- |
| Inspect the catalog offline | `finance-mcp run news_catalog` | Uses this directory's workspace and starts no schedules |
| Serve already saved news only | Start only the news plugin with both schedules disabled, as below | Existing articles remain readable without contacting providers |
| Repair one dataset | [Run one local download](downloads.md) | Keep download jobs off the shared service |

```sh
finance-mcp start 'plugins=["finance-news"]' \
  schedules.finance-news.news_poll_cron.enabled=false \
  schedules.finance-news.news_calendar_cron.enabled=false
```

## Startup options and client addresses

| Startup option | Default | Purpose |
| --- | --- | --- |
| `service.host` | `127.0.0.1` | Listener address. Access from another machine requires authentication |
| `service.port` | `8080` | Port shared by CLI, HTTP and MCP, from 1 to 65535 |
| `workspace.root` | `.finance-mcp/` | Service state and data, relative to the launch directory |
| `config` | `default` | Use `config=app.yaml` for a file, `config=default,app.yaml` to layer overrides |
| `service.mcp.enabled` | `true` | Set to `false` to disable MCP while retaining CLI and HTTP |
| `service.mcp.path` | `/mcp` | Path for MCP clients |
| `service.mcp.prefix` | Empty | Prefix MCP tools only. CLI and HTTP keep the original name |
| `service.token_env` | `FINANCE_MCP_TOKEN` | Server variable holding the service token. If a deployment overrides this name, the remote CLI still expects the same value in `FINANCE_MCP_TOKEN` |

For example, stop the previous service and use port 8090 in terminal A.

```sh
# Optional overrides. This example changes only the port.
finance-mcp start service.host=127.0.0.1 service.port=8090 workspace.root=.finance-mcp
```

In terminal B, set `FINANCE_MCP_URL` to the service root without `/mcp` or a job name. This changes the client destination only.

```sh
export FINANCE_MCP_URL=http://127.0.0.1:8090
finance-mcp health_check
finance-mcp news_read source=cls limit=5
```

MCP now connects to `http://127.0.0.1:8090/mcp`. Send HTTP requests to `http://127.0.0.1:8090/jobs/news_read`. Before returning to the defaults, run `finance-mcp daemon stop` from the launch directory and `unset FINANCE_MCP_URL` on the client.

## When a token is required

For a direct `finance-mcp start`, loopback clients can call public jobs without a token until you set the selected server variable (default `FINANCE_MCP_TOKEN`). [SSH deployment](maintenance.md) always requires a token in the server’s private `.env`. Once configured, all remote calls, including health checks, require the same token. Configure authentication before binding to a non-loopback address.

Generate a private value once with `openssl rand -hex 32` and use it in both terminals. The CLI reads `.env` in the launch directory. Exported values take precedence and an explicit `--env-file` overrides both. Keep tokens out of YAML, Skills and source control.

**Terminal A starts the service**

```sh
# Optional on loopback. Authentication is required for non-loopback listeners.
export FINANCE_MCP_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**Terminal B verifies CLI and HTTP**

```sh
export FINANCE_MCP_TOKEN="<same-private-token>"
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FINANCE_MCP_TOKEN" --json '{"source":"cls","limit":5}' http://127.0.0.1:8080/jobs/news_read
```

In your MCP client, select Streamable HTTP, connect to `http://127.0.0.1:8080/mcp` and supply the same Bearer token. A missing or invalid token returns HTTP 401. The embedded SDK runs outside service authentication.

For other machines, configure credentials before running `finance-mcp start service.host=0.0.0.0 service.port=8080`. Clients use a reachable hostname or IP, preferably through an HTTPS reverse proxy. The wildcard address is for binding only. After changing credentials or configuration, run `finance-mcp daemon stop` and start again. To restore anonymous loopback access, remove the token from both shells and the launch directory’s `.env` before starting the local service again.

## Choose a workspace

The default is `.finance-mcp/` under the launch directory. To share local files across commands, pass the same absolute `workspace.root` each time, including when starting a server or using `daemon`. Remote clients always use the server’s workspace.

Set `workspace.root` to the workspace root and `workspace.resource_dir` to a relative path under it (default `resource`). For example, `finance-mcp start workspace.root=/data/finance workspace.resource_dir=feeds` puts `market/`, `news/` and `tushare/` under `/data/finance/feeds/`.

To separate data and service state, save this as `app.yaml` and run `finance-mcp config check config=app.yaml`. Both `workspace.root` and an explicit `workspace.state_root` resolve from the launch directory. Omit these fields or use `null` for defaults. Empty strings fail validation. This example puts market data under `finance/feeds/tushare` and logs under `run/logs/local`. Use the same configuration for daemon commands.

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

`workspace` controls shared paths. The full component name `finance-tushare.default` targets one provider and replaces its A-share index list. To switch to another registered implementation, set `backend` on that instance, put its options in `settings` and select its dependencies in `refs`.

## Configure provider keys

Set provider credentials in the collecting process. The service reads them from its launch directory’s private `.env` or the launching shell. A local `run` uses its own environment. The SDK reads process variables directly.

| Variable | Effect when unset |
| --- | --- |
| `GOLD_API_KEY` | Daily metal bars are disabled. Check `metals_daily.enabled` with `finance-mcp market_catalog` |
| `FINANCE_METALS_ENABLED` | Spot sampling is on. Set `0` to disable both spot and daily metals |
| `TUSHARE_TOKEN` | Scheduled Tushare requests skip collection. Local files remain readable |
| `TUSHARE_RPM` | 300 requests per minute for the same token and resource directory. Adjust to your [account quota](tushare/limits.md) |
| `TUSHARE_BASE_URL` | `https://api.tushare.pro`. Only override with a trusted endpoint, which receives the provider token |

A worker restart reuses the supervisor’s environment. To load edited files or shell values, run `finance-mcp daemon stop` and start the service again. Managed SSH deployments use [`manage.sh restart`](maintenance.md).

## Schedule downloads

![Scheduled updates in Shanghai time](../figure/schedules.svg)

If the previous example is still running, first run `finance-mcp daemon stop` from the launch directory.

The six jobs below also run at startup. The [13 Tushare jobs](tushare/schedule.md) run at scheduled times and use account quota when `TUSHARE_TOKEN` is set. Without it they skip with `metadata.skipped=missing_tushare_token`. This example starts only the news and market plugins.

```sh
finance-mcp start 'plugins=["finance-news","finance-market"]'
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

## Choose plugins and public jobs

The [default configuration](../../finance_mcp/builtin/config/default.yaml) selects three independent plugins. Installation, preflight, `run` and the embedded SDK launch no scheduled downloads. Starting a service runs the enabled schedules.

| Plugin | Public jobs | Total jobs | Schedules |
| --- | --- | --- | --- |
| [finance-news](../../finance_mcp/plugins/news/plugin.yaml) | `news_catalog`, `news_read`, `news_read_changes` | 6 | 2 |
| [finance-market](../../finance_mcp/plugins/market/plugin.yaml) | `market_catalog`, `market_read`, `market_coverage` | 10 | 4 |
| [finance-tushare](../../finance_mcp/plugins/tushare/plugin.yaml) | `tushare_catalog` | 18 | 13 |

Together with `version`, `help` and `health_check` this gives 10 public jobs by default. The CLI `plugins` argument replaces the selection. YAML layers combine plugin lists in order, keeping each name once. For a news-only YAML file, use `plugins: [finance-news]` and omit `extends: default`. News alone publishes six jobs. An empty list publishes just the three system jobs.

```sh
finance-mcp plugin list
finance-mcp config check 'plugins=["finance-news"]'
finance-mcp run 'plugins=[]' help
finance-mcp start 'plugins=["finance-news"]'
```

Set `expose: true` on the fully qualified job to make it available through local `run`, remote CLI, HTTP and MCP. A valid service token grants access to every published job. It cannot publish hidden jobs or grant provider access. Internal SDK calls and scheduled jobs can still run hidden jobs. For example, save this as `app.yaml` to allow one manual download, skip the immediate news poll and turn off calendar collection entirely.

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

`on_start: true` runs the scheduled job immediately. A job name such as `market_daily_init` selects a separate startup job. To practice the manual examples, save the [operator example](../examples/operations.yaml) as `operations.yaml` and keep only the required jobs. Use `finance-mcp run config=operations.yaml news_download 'sources=["cls"]'` locally, or set `FINANCE_MCP_TOKEN` before starting a service with `finance-mcp start config=operations.yaml`. Review `finance-mcp help` before invoking commands that spend quota.

## Check or stop the service

From the launch directory, repeat the startup configuration and any overrides for `workspace.root`, `workspace.state_root` and `workspace.instance`. For example, use `finance-mcp daemon status config=app.yaml` for the configuration above. With default settings, run the following commands.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[Connect an agent](agents.md) · [Job reference](tools.md) · [Documentation](index.md)
