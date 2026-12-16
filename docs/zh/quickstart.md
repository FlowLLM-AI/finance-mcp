# 快速开始

[English](../en/quickstart.md)

在 Linux 或 macOS 上使用 Python 3.11 及以上版本查看本地数据目录。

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

数据目录来自应用配置。数据源或数据集有随包提供的说明时，`has_notes` 为真。示例省略了执行 ID 与耗时。

## 查看已保存版本

在同一目录启动服务，确保使用同一份工作区。

```sh
finance-mcp start
```

另开一个终端，读取数据源使用经验，再列出本地日行情分区。

```sh
finance-mcp data_notes provider=tushare language=zh
finance-mcp data_list connector=daily limit=5
```

首次运行时，`items` 是空数组。[采集数据](collection.md)后，按 `next_cursor` 翻页，直到它为 null。[Python 示例](agents.md)展示了如何把一条记录的完整版本键传给 `data_read`。

服务默认监听 `127.0.0.1:8080`，按 Ctrl+C 停止。要修改端口或限制访问，请看[配置说明](configuration.md)。
