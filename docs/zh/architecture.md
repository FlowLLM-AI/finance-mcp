# 应用架构

[English](../en/architecture.md)

[FinanceMcpApp](../../finance_mcp/app.py) 负责组装 FlowLLM 应用。运行 `finance-mcp start` 后，远程 CLI、HTTP 和 MCP 共用服务端工作区。Python SDK 和 `start job=…` 在当前进程执行。四种入口都由 Job 定义工作内容，再由 Step 校验参数并读写数据。

## 跟踪一次读取

终端 B 执行 `finance-mcp cls_news_read limit=5`，可沿着[服务请求](api.md)跟踪一次读取。下面的 SDK 示例可以单独运行。它在空工作区打印 0。

```python
import asyncio

from finance_mcp import FinanceMcpApp


async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("cls_news_read", limit=5)
        if not result.success:
            raise RuntimeError(result.metadata["error"])
        print(len(result.answer["items"]))


asyncio.run(main())
```

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) 将 `cls_news_read` 映射到 `cls_news_read_step`。应用从 [steps](../../finance_mcp/steps/__init__.py) 和 [connector](../../finance_mcp/components/connector/__init__.py) 加载导出的实现类。
2. [ClsNewsReadStep](../../finance_mcp/steps/connector/news/cls.py) 用 `NewsRead` 校验参数，检查调用者对 `cls_news` 的权限。读取本地 JSONL 时会锁定目录，只有传入读者名才更新 `cursors.json`。
3. Step 把包含 `items` 的字典写入 `response.answer`，FlowLLM 再将结果和 `success`、`metadata` 一起返回。

## 跟踪一次下载

| 任务 | Step | 文件与合并依据 |
| --- | --- | --- |
| `cls_news_download`、`cls_news_cron` | [ClsNewsDownloadStep](../../finance_mcp/steps/connector/news/cls.py) | 按北京时间每天一个 JSONL，按 `news_id` 合并 |
| `binance_klines_download`、`binance_klines_cron` | [BinanceKlinesDownloadStep](../../finance_mcp/steps/connector/binance/klines.py) | 每个交易对按 UTC 日期保存 Parquet，按 `open_time` 合并 |

定时任务在启动时和每次触发时复用下载 Step。`download()` 通过 [HTTP 工具](../../finance_mcp/utils/http.py)把数据取到内存。`execute()` 检查目标权限、决定时间范围，调用[文件工具](../../finance_mcp/utils/files.py)加目录锁并原子替换文件。

从 Python 调用 `await BinanceKlinesDownloadStep.download_daily("BTCUSDT")` 可直接读取北京时间当天的一根日 K。返回字典中的 `open_time` 是带时区的午夜时间，`open` 和 `close` 是十进制开盘价和最新价。当天尚未收盘，结果只在内存里使用，不写入分钟线文件。

每次原子替换只涉及一个文件。长区间 K 线按每批最多 7 天保存。中途打断后，可再次下载同一固定区间，写入时会和已有记录合并。

## 新增数据源

按天写文件的来源可以直接用 Step。需要逐页保存进度、单独保留每次修订或发送完成事件时，考虑[自定义连接器](data.md)。内置任务直接读写上表中的文件。

[开发与测试](../../CONTRIBUTING_ZH.md) · [任务参考](tools.md) · [文档首页](index.md)
