# Quickstart

[中文](../zh/quickstart.md)

Check which sources are available, then read up to five saved CLS headlines. Use the same Python 3.11+ environment in two Linux or macOS terminals.

## 1. Choose an installation method

Both options install the news, market and Tushare plugins and `reme-app`.

### Install from PyPI

<!-- example setup -->

```sh
pip install finance-mcp
```

### Install from source

<!-- example source -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
pip install .
```

For editable installs, see [Contributing](../../CONTRIBUTING.md). To explore data without a service or a provider account, [replay a simulated correction](replay.md).

## 2. Start the service in terminal A and leave it running

The default start command enables 19 schedules. It contacts providers, writes to `.finance-mcp/` and can use account quota. [Check credentials and plugins](configuration.md) first.

- To inspect the catalog offline, run `finance-mcp run news_catalog` and stop here.
- To query saved headlines, [start the news service with both schedules disabled](configuration.md#pick-the-smallest-access-scope) and continue to step 3.
- For automatic collection, run the command below in terminal A.

<!-- example start -->

```sh
finance-mcp start
```

## 3. List sources in terminal B

<!-- example run -->

```sh
finance-mcp news_catalog --json
```

`answer.cls.history: true` means that this source supports historical downloads. Check `last_success` for the latest successful poll and `latest` for the latest publication timestamp observed by the collector. The initial poll may still be in progress.

Now read up to five saved headlines.

<!-- example snapshot -->

```sh
finance-mcp news_read source=cls limit=5
```

The CLI prints the answer by default. An empty `items` list means there are no matching articles yet. This read leaves your subscription position unchanged. Add `--json` to see the full response. Here is an excerpt from an empty workspace.

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "news_read" }
}
```

If port 8080 is busy, append `service.port=8090` to the selected start command in terminal A and `export FINANCE_MCP_URL=http://127.0.0.1:8090` in terminal B. [Diagnose missing results](troubleshooting.md) before downloading. Run `finance-mcp daemon stop` in the launch directory to stop this service. Run `unset FINANCE_MCP_URL` to go back to the default address.

[Connect an agent](agents.md) · [Compare CLI, MCP, HTTP and Python](api.md) · [Check for gaps](downloads.md)
