# Quickstart

[中文](../zh/quickstart.md)

Check which sources are available, then read up to five saved CLS headlines. Use the same Python 3.11+ environment in two Linux or macOS terminals.

## 1. Install Finance MCP from the repository root

If the required FlowLLM version is not on PyPI yet, [build its wheel](../../CONTRIBUTING.md#set-up-a-development-environment) first.

<!-- example setup -->

```sh
python -m pip install .
```

To install the published package instead, run `python -m pip install finance-mcp`. For an editable checkout and test tools, see [Contributing](../../CONTRIBUTING.md).

## 2. Start the service in terminal A and leave it running

Starting the service enables 19 schedules. It contacts providers, writes to `.finance-mcp/` and can use your account quota. [Check credentials and choose plugins](configuration.md) first. For an offline preview, run `finance-mcp run news_catalog` and skip the service steps.

<!-- example start -->

```sh
finance-mcp start
```

## 3. List sources in terminal B

<!-- example run -->

```sh
finance-mcp news_catalog
```

Look for `cls.history: true`. This means CLS supports historical downloads. Check `cls.last_success` to see whether collection has succeeded yet.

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
