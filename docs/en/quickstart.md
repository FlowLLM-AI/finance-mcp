# Quickstart

[中文](../zh/quickstart.md)

Run the local catalog on Linux or macOS with Python 3.11+.

```sh
git clone https://github.com/FlowLLM-AI/finance-mcp.git &&
cd finance-mcp &&
pip install -c constraints.txt -e .
```

```sh
finance-mcp start job=data_notes
```

```json
{
  "success": true,
  "answer": [
    { "connector": "cls", "provider": "tushare", "dataset": "news", "has_notes": true },
    { "connector": "daily", "provider": "tushare", "dataset": "daily", "has_notes": true },
    { "connector": "gold", "provider": "tushare", "dataset": "sge_daily", "has_notes": true },
    { "connector": "btc", "provider": "binance", "dataset": "klines", "has_notes": false }
  ],
  "metadata": { "job": "data_notes" }
}
```

The catalog comes from the application configuration. `has_notes` is true when the provider or dataset has bundled notes. Execution IDs and timing are omitted here.

## Read saved versions

Start the service from the same working directory so it sees the same workspace.

```sh
finance-mcp start
```

In a second terminal, read the provider notes and list saved daily partitions.

```sh
finance-mcp data_notes provider=tushare language=en
finance-mcp data_list connector=daily limit=5
```

A fresh workspace returns an empty `items` array. [Collect data](collection.md) to populate it. Follow `next_cursor` until it is null. Use [the Python example](agents.md) to pass an entire item key to `data_read`.

The default service listens on `127.0.0.1:8080`. Stop it with Ctrl+C. See [configuration](configuration.md) to change the port or restrict access.
