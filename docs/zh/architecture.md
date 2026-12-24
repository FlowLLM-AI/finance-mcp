# 应用架构

[English](../en/architecture.md)

从上游响应追到本地读取，先确定谁负责调度和存储。服务模式和嵌入模式复用取数函数，数据归各自的应用管理。

[FinanceMcpApp](../../finance_mcp/app.py) 负责组装 FlowLLM 应用。运行 `finance-mcp start` 后，远程 CLI、HTTP 和 MCP 共用服务端工作区。Python SDK 和 `run …` 在当前进程执行。四种入口都由 Job 定义工作内容，再由 Step 校验参数并读写数据。

| 想改变什么 | 从哪里开始 |
| --- | --- |
| 哪些任务可见、何时运行 | [预设配置](../../finance_mcp/builtin/config/default.yaml) |
| 谁能查询某个来源、允许传什么日期 | 对应任务的 [Step](../../finance_mcp/steps/) |
| 如何解析上游结果、如何发布分区 | 对应领域的[组件](../../finance_mcp/components/) |

## 谁负责存储？

![服务模式和嵌入模式的数据归属](../figure/embedded.svg)

Finance Watch 直接调用[新闻组件](../../finance_mcp/components/news/)和[行情组件](../../finance_mcp/components/market/)，在内存中获取新闻、发布日历和行情。采集周期、去重、游标提交都由 Watch 管理，数据交给 ReMe 配置的存储后端。无需启动 Finance MCP 服务，也无需共享文件目录。

## 组件怎么选

`base.py` 定义一类数据源的接口。配置把实例名对应到具体实现。例如美联储和欧洲央行各有一个实例，两者共用 [RssNews](../../finance_mcp/components/news/backends/rolling.py)，各自保存采集进度。

```yaml
components:
  news:
    fed: {backend: rss}
    ecb: {backend: rss}
```

新闻和行情的 Step 先检查整批目标的权限，再按目录中已配置的名称获取 [BaseNews](../../finance_mcp/components/news/base.py) 或 [BaseMarket](../../finance_mcp/components/market/base.py) 实例。请求只能选择来源或标的，后端由部署配置决定。Tushare 使用固定的 `Ref(BaseTushare)`，默认选用 [TusharePro](../../finance_mcp/components/tushare/pro.py)。

| 位置 | 负责什么 |
| --- | --- |
| 新闻和行情的 `providers/` | 直接请求和解析上游数据，可在其他应用独立使用 |
| 新闻和行情的 `backends/` | 实现基类，接入配置和共享资源 |
| 各领域的 `store.py` | 存储、读取和恢复本地数据 |
| Tushare 的 [collection](../../finance_mcp/components/tushare/collection/) 和 [pagination](../../finance_mcp/components/tushare/pagination/) | 安排分区、恢复下载、检查分页边界并发布版本 |
| Tushare 的 [query](../../finance_mcp/components/tushare/query/)、[quality](../../finance_mcp/components/tushare/quality/) 和 [audit](../../finance_mcp/components/tushare/audit/) | 按权限读取视图，复用完整性检查，生成只读巡检报告 |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) 把 `news_read` 绑定到 `NewsRead`。[FinanceMcpApp](../../finance_mcp/app.py) 注册组件和行情、新闻、Tushare 三个模块。FlowLLM 从各模块的 `__all__` 加载 Step。
2. [NewsRead](../../finance_mcp/steps/news/query.py) 用 `NewsQuery` 校验参数，检查调用者对 `cls` 的权限。读取本地 JSONL 时会锁定目录，只有传入读者名才更新 `cursors.json`。
3. Step 把包含 `items` 的字典写入 `response.answer`，FlowLLM 再将结果和 `success`、`metadata` 一起返回。

## 跟踪一次下载

| 任务 | Step | 文件与合并依据 |
| --- | --- | --- |
| `news_download`、`news_poll_cron` | [NewsDownload](../../finance_mcp/steps/news/download.py) | 按北京时间收到日期追加版本 |
| `market_download`、`market_minutes_cron` | [MarketDownload](../../finance_mcp/steps/market/download.py) | 日线按年、分钟线按 UTC 日保存 Parquet |

`schedules` 声明时间、触发的 `job` 和可选的启动任务 `init_job`。内部任务从 `steps[].settings.batch` 校验固定批次，远程任务校验调用参数，两者共用采集逻辑。Step 检查目标权限并选择日期，数据源负责取数，存储代码通过[文件工具](../../finance_mcp/utils/files.py)加锁并原子替换文件。取消下载时，已开始的写盘操作完成后才会释放占用。

每次原子替换只涉及一个文件。长区间 K 线按每批最多 7 天保存。中途打断后，可再次下载同一固定区间，写入时会和已有记录合并。

## 嵌入其他应用

```python
from finance_mcp.components.market import binance, commodities
from finance_mcp.components.news import cls, rolling
```

| 调用 | 返回值 |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | 财联社的 `items` 和 `next_cursor`。起止时间需要带时区。首次使用 `cursor=None`，保存本页时一起提交游标。 |
| `await rolling.download("fed")` | 美联储当前发布窗口。传入 `"fomc_calendar"` 可读取会议日历。 |
| `await binance.current_day("BTCUSDT")` | 北京时间当天尚未收盘的日线，`closed=False`，`close` 是最新价。已收盘分钟线用 `binance.history("BTCUSDT", start, end, daily=False)`。起止时间要带时区并对齐整分钟，结束时间不含在内。查日线用 `daily=True`，起止时间对齐北京时间零点。 |
| `await commodities.spot("XAU")` | 黄金快照。金银历史日线使用 `commodities.daily`，由调用方提供每次请求前检查额度的回调。 |

## 新增数据源

把来源请求与解析放进对应领域的 `components/` 子目录，归档逻辑放入同目录的 `store.py`。优先复用 `steps/` 中同名领域的下载与查询入口。多个任务需要共享请求额度和存储时，参考 [Tushare 组件](data.md)。每个 Step 在访问数据前检查当前调用者的权限。

[开发与测试](../../CONTRIBUTING_ZH.md) · [任务参考](tools.md) · [文档首页](index.md)
