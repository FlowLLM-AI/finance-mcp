# Service settings, authentication and schedules

[中文](../zh/configuration.md)

By [default](../../finance_mcp/builtin/config/default.yaml), `finance-mcp start` serves data jobs on `127.0.0.1:8080`. Scheduled downloads are off. Stop the service before switching examples in the same workspace.

Set `workspace_dir` to the workspace root and `resource_dir` to a relative path under it (default `resource`). For example, `finance-mcp start workspace_dir=/data/finance resource_dir=feeds` puts the three sources under `/data/finance/feeds/`.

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
finance-mcp cls_news_read limit=5
```

MCP now connects to `http://127.0.0.1:8090/mcp`. Send HTTP requests to `http://127.0.0.1:8090/cls_news_read`. Before returning to the defaults, run `finance-mcp daemon stop` from the launch directory and `unset FLOWLLM_URL` on the client.

## When a token is required

The default listener is `http://127.0.0.1:8080` on this machine. No token is needed until you set `FLOWLLM_TOKEN` on the server or configure role tokens. Then every remote request, including health checks, needs a valid token. The CLI reads it from the environment. HTTP and MCP use Bearer authentication. Binding to a non-loopback address requires authentication.

For a local test, generate one value with `openssl rand -hex 32` and use that same value in both terminals. Replace the placeholders below. The app does not load `.env` automatically. Keep tokens out of YAML, skills and Git.

**Terminal A starts the service**

```sh
# Optional on loopback. Authentication is required for non-loopback listeners.
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp start service.host=127.0.0.1 service.port=8080
```

**Terminal B verifies CLI and HTTP**

```sh
export FLOWLLM_TOKEN="<same-private-token>"
finance-mcp cls_news_read limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"limit":5}' http://127.0.0.1:8080/cls_news_read
```

In your MCP client, select Streamable HTTP, connect to `http://127.0.0.1:8080/mcp` and supply the same Bearer token. A missing or invalid token returns HTTP 401. Restricted users see only authorized tools. The embedded SDK runs outside service authentication.

For other machines, configure credentials before running `finance-mcp start service.host=0.0.0.0 service.port=8080`. Clients use a reachable hostname or IP, preferably through an HTTPS reverse proxy. The wildcard address is for binding only. After changing credentials or configuration, run `finance-mcp daemon stop` and start again. To restore anonymous local access, run `unset FLOWLLM_TOKEN` in both terminals and remove role token mappings.

## Choose a workspace

The default is `.finance-mcp/` under the launch directory. To share local files across commands, pass the same absolute `workspace_dir` each time, including when starting a server or using `daemon`. Remote clients always use the server’s workspace.

## Schedule downloads

If the previous example is still running, first run `finance-mcp daemon stop` from the launch directory.

The following options enable automatic downloads. Use `finance-mcp cls_news_read limit=5` in a second terminal to check the saved articles.

```sh
finance-mcp start jobs.cls_news_cron.enabled=true jobs.binance_klines_cron.enabled=true
```

| Job | At startup | Scheduled runs |
| --- | --- | --- |
| `cls_news_cron` | Update CLS news once | Every five minutes |
| `binance_klines_cron` | Update BTCUSDT once | Every minute |

Keep only the switch you need. The scheduler uses `Asia/Shanghai` and adds a random delay of 0–5 seconds to each scheduled download. Network and write time add to that delay. Scheduling keeps UTC partitioning for candles.

## Control access

Set `jobs.<job>.enable_serve=false` to hide a job from the remote CLI, HTTP and MCP. The SDK and scheduler are unaffected. Use `jobs.<job>.requires_auth=true` to exclude it from anonymous access.

With no credentials configured, local processes can list the catalog and use news and Binance jobs. Disable the two public downloads to keep the reader and catalog.

```sh
finance-mcp start jobs.cls_news_download.enable_serve=false jobs.binance_klines_download.enable_serve=false
```

Run `finance-mcp cls_news_read limit=5` in another terminal. For a different address, set `FLOWLLM_URL` on the CLI client. Append `/mcp` to the base URL for MCP.

To require authentication, set a private `FLOWLLM_TOKEN` on the server before startup. The CLI reads the same variable. HTTP and MCP clients use the token as a bearer credential. See [example.env](../../example.env).

## Give an agent a separate token

For a service that downloads news and lets a client query it, save this as `news.yaml`. Set `NEWS_TOKEN` in the server environment to a private value distinct from the administrator token. Keep secrets out of the file.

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

Start with `finance-mcp start config=news.yaml`. Give the client the reader token as its `FLOWLLM_TOKEN`. The reader can call `finance-mcp health_check`, `finance-mcp help` and `finance-mcp build_skill`. Of the data jobs, it can only read saved news and can advance a cursor if it sends `consumer`. Omit that field for previews.

## Check or stop the service

Run these from the launch directory. If you started with a custom configuration or workspace, append the same `config=...` or `workspace_dir=...`.

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[Connect an agent](agents.md) · [Job reference](tools.md) · [Documentation](index.md)
