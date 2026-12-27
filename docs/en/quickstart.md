# Quickstart

[中文](../zh/quickstart.md)

Check which sources are available, then read up to five saved CLS headlines. Use the same Python 3.11+ environment in two Linux or macOS terminals.

## 1. Choose an installation method

Use Python 3.11+ on Linux or macOS. Choose one installation method. Both install the news, market and Tushare plugins and `reme-ai[core]>=0.5.0,<0.6`.

### Install from PyPI

<!-- example setup -->

```sh
python -m pip install finance-mcp
```

### Install from source

<!-- example source -->

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git
cd finance-mcp
python -m pip install .
```

For editable installs, see [Contributing](../../CONTRIBUTING.md). To explore data without a service or a provider account, [replay a simulated correction](replay.md).

## 2. Start the service in terminal A and leave it running

Starting the service enables 19 schedules. It contacts providers, writes to `.finance-mcp/` and can use your account quota. [Check credentials and choose plugins](configuration.md) first. For an offline preview, run `finance-mcp run news_catalog` and skip the service steps.

<!-- example start -->

```sh
finance-mcp start
```

## 3. List sources in terminal B

<!-- example run -->

```sh
finance-mcp news_catalog --json
```

Look for `answer.cls.history: true`. This means CLS supports historical downloads. Check `answer.cls.last_success` to see whether collection has succeeded yet.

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

If the client cannot connect, check terminal A and the [service address](configuration.md). If port 8080 is busy, change it in both terminals. If articles are missing, [check the collection window](news.md). When finished, stop the service with `finance-mcp daemon stop` from the launch directory.

[Connect an agent](agents.md) · [Compare CLI, MCP, HTTP and Python](api.md) · [Check for gaps](downloads.md) · [Documentation](index.md)

[Why are there no results?](troubleshooting.md) · [Replay a correction offline](replay.md)
