# 应用架构

[English](../en/architecture.md)

从上游响应追到本地读取，先确定谁负责调度和存储。服务模式和嵌入模式复用取数函数，数据归各自的应用管理。

[FinanceMcpApp](../../finance_mcp/app.py) 负责组装 FlowLLM 应用。运行 `finance-mcp start` 后，远程 CLI、HTTP 和 MCP 共用服务端工作区。Python SDK 和 `start job=…` 在当前进程执行。四种入口都由 Job 定义工作内容，再由 Step 校验参数并读写数据。

## 谁负责存储？

![服务模式和嵌入模式的数据归属](../figure/embedded.svg)

Finance Watch 可通过 `finance_mcp.feeds` 在内存中取财联社变更和币安当日日线。采集周期、去重、游标提交都由 Watch 管理，数据交给 ReMe 配置的存储后端。无需启动 Finance MCP 服务，也无需共享文件目录。

## 跟踪一次读取

终端 B 执行 `finance-mcp news_read source=cls limit=5`，可沿着[服务请求](api.md)跟踪一次读取。下面的 SDK 示例可以单独运行。它在空工作区打印 0。

```python
import asyncio

from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        if not result.success:
            raise RuntimeError(result.metadata["error"])
        print(len(result.answer["items"]))


asyncio.run(main())
```

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) 把 `news_read` 绑定到 `NewsRead`。应用从 [steps](../../finance_mcp/steps/__init__.py) 和 [components](../../finance_mcp/components/__init__.py) 加载导出的实现类。
2. [NewsRead](../../finance_mcp/steps/news.py) 用 `NewsQuery` 校验参数，检查调用者对 `cls` 的权限。读取本地 JSONL 时会锁定目录，只有传入读者名才更新 `cursors.json`。
3. Step 把包含 `items` 的字典写入 `response.answer`，FlowLLM 再将结果和 `success`、`metadata` 一起返回。

## 跟踪一次下载

| 任务 | Step | 文件与合并依据 |
| --- | --- | --- |
| `news_download`、`news_poll_cron` | [NewsDownload](../../finance_mcp/steps/news.py) | 按北京时间收到日期追加版本 |
| `market_download`、`market_minutes_cron` | [MarketDownload](../../finance_mcp/steps/market.py) | 日线按年、分钟线按 UTC 日保存 Parquet |

定时任务在启动时和每次触发时复用下载 Step。`download()` 通过 [HTTP 工具](../../finance_mcp/utils/http.py)把数据取到内存。`execute()` 检查目标权限、决定时间范围，调用[文件工具](../../finance_mcp/utils/files.py)加目录锁并原子替换文件。

使用 `from finance_mcp import feeds` 获取内存数据。调用 `await feeds.news_read(source="cls", start=start, end=end, cursor=cursor, limit=20)` 取得 `items` 和 `next_cursor`。起止时间需要带时区。首次传 `cursor=None`，后续持久化本页时一起保存游标。

从 Python 调用 `await feeds.market_realtime(dataset="binance_daily", symbol="BTCUSDT")` 可直接读取北京时间当天的一根日 K。返回字典中的 `open_time` 是带时区的午夜时间，`open` 和 `close` 是十进制开盘价和最新价。当天尚未收盘，结果只在内存里使用，不写入分钟线文件。

每次原子替换只涉及一个文件。长区间 K 线按每批最多 7 天保存。中途打断后，可再次下载同一固定区间，写入时会和已有记录合并。

## 新增数据源

按天写文件的数据源可直接用 Step。多个任务需要共享请求额度和存储时，参考 [Tushare 组件](data.md)。每个 Step 在访问数据前检查当前调用者的权限。

[开发与测试](../../CONTRIBUTING_ZH.md) · [任务参考](tools.md) · [文档首页](index.md)
