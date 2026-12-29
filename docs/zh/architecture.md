# 应用架构

[English](../en/architecture.md)

从上游响应追到本地读取，先确定谁负责调度和存储。服务模式和嵌入模式复用取数函数，数据归各自的应用管理。

[FinanceMcpApp](../../finance_mcp/core/application.py) 直接继承 `reme_app.Application`，负责应用名、版本和[默认配置](../../finance_mcp/builtin/config/default.yaml)。入口组 `finance_mcp.plugins` 中的 `finance` 指向[一份清单](../../finance_mcp/plugins/finance/plugin.yaml)。新闻、行情和 Tushare 共用这份清单，各自维护组件、输入模型和处理步骤。

运行 `finance-mcp start` 后，远程 CLI、HTTP 和 MCP 共用服务端工作区。Python SDK 和 `run …` 在当前进程执行。四种入口都由 Job 定义工作内容，再由 Step 校验参数并读写数据。

| 想改变什么 | 从哪里开始 |
| --- | --- |
| 哪些任务可见、何时运行 | [插件清单](../../finance_mcp/plugins/finance/plugin.yaml) |
| 参数和日期范围 | [新闻输入](../../finance_mcp/plugins/finance/schema/news.py)、[行情输入](../../finance_mcp/plugins/finance/schema/market.py)、[Tushare 输入](../../finance_mcp/plugins/finance/schema/tushare.py) |
| 本次请求使用哪些已配置来源 | 任务对应的 [Step](../../finance_mcp/plugins/finance/steps/news/) |
| 如何解析上游结果、如何发布分区 | 对应领域的[来源](../../finance_mcp/plugins/finance/providers/news/)和[存储](../../finance_mcp/plugins/finance/data/news/) |

## 插件怎样加载

1. [入口点](../../pyproject.toml)把 `finance` 指向 [`plugins/finance/`](../../finance_mcp/plugins/finance/)。配置传 `plugins=[]` 时，只加载系统任务。
2. [清单](../../finance_mcp/plugins/finance/plugin.yaml)中，`backends` 列出实现类所在的模块。以读新闻为例，`steps.news.query` 注册 `news_read_step`，调用方使用任务名 `news_read`。
3. 组件包从 `base.py` 导出接口，从各实现模块导出具体类。`__init__.py` 只负责导入和声明 `__all__`。直接导入数据来源和存档时，无需启动应用。

## 谁负责存储？

![服务模式和嵌入模式的数据归属](../figure/embedded.svg)

嵌入式应用可以直接调用[新闻](../../finance_mcp/plugins/finance/providers/news/)和[行情](../../finance_mcp/plugins/finance/providers/market/)采集函数，自行调度、去重并保存结果。

## 组件怎么选

`components/<domain>/base.py` 定义一类数据源的接口。配置把实例名对应到具体实现。例如美联储和欧洲央行各有一个实例，两者共用 [RssNews](../../finance_mcp/plugins/finance/components/news/rolling.py)，各自保存采集进度。实例名 `fed` 同时用于目录和归档。同一组件类型下，两个插件不能声明同名实例。同一 Step 里每个数据源只绑定一次。

```yaml
components:
  news:
    fed:
      backend: rss
    ecb:
      backend: rss
```

新闻源继承 `BaseNews`。它的 `fetch` 方法接收 `NewsWindow`，其中包含起止时刻和上次轮询的记录。

```python
from finance_mcp.plugins.finance.components.news import BaseNews
from finance_mcp.plugins.finance.schema import NewsWindow
```

新闻和行情的 Step 声明 `Ref(BaseNews, many=True)` 或 `Ref(BaseMarket, many=True)`，清单列出绑定的来源。取数前先检查整批请求的来源、区间和标的。Tushare 的采集 Step 通过 `Ref(BaseTushare)` 注入默认的 [TusharePro](../../finance_mcp/plugins/finance/components/tushare/pro.py) 实例。

托管的 Tushare 组件将额度和请求记录保存在 `<workspace>/<resource_dir>/tushare`。需要独立存储的进程可[单独创建 Tushare 组件](data.md)。

| 位置 | 负责什么 |
| --- | --- |
| [共用模型](../../finance_mcp/plugins/finance/schema/common.py)和 [Step 基类](../../finance_mcp/plugins/finance/steps/base.py) | 约束日期与固定批次，把存储异常转为任务错误 |
| 新闻和行情的 `providers/` | 直接请求和解析上游数据，可在其他应用独立使用 |
| 新闻和行情的 `components/` | 实现基类，接入配置和共享资源 |
| 各领域的 `data/<domain>/store.py` | 存储、读取和恢复本地数据 |
| Tushare 的 [collection](../../finance_mcp/plugins/finance/data/tushare/collection/) 和[分页读取](../../finance_mcp/plugins/finance/providers/tushare/response.py) | 安排分区、恢复下载、检查分页边界并发布版本 |
| Tushare 的 [query](../../finance_mcp/plugins/finance/data/tushare/query/)、[quality](../../finance_mcp/plugins/finance/data/tushare/quality/) 和 [audit](../../finance_mcp/plugins/finance/data/tushare/audit/) | 读取已发布的视图，复用完整性检查，生成只读巡检报告 |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) 选择 `finance`。[插件清单](../../finance_mcp/plugins/finance/plugin.yaml) 列出直接定义 `@register` 类的模块，并把 `news_read` 绑定到 `NewsReadStep`。
2. [NewsReadStep](../../finance_mcp/plugins/finance/steps/news/query.py) 从 `ctx.request` 读取校验后的 `NewsReadRequest`。存储层按新闻选取一个可见版本。只有 `news_read_changes` 的具名读者模式会更新 `cursors.json`。
3. Step 返回含 `items` 的字典。框架将它放入 `answer`，并附上 `success` 和 `metadata`。

## 跟踪一次下载

| 任务 | Step | 文件与合并依据 |
| --- | --- | --- |
| `news_download`、`news_poll_cron` | [NewsDownloadStep / ScheduledNewsDownloadStep](../../finance_mcp/plugins/finance/steps/news/download.py) | 按北京时间收到日期追加版本 |
| `market_download`、`market_minutes_cron` | [MarketDownloadStep / ScheduledMarketDownloadStep](../../finance_mcp/plugins/finance/steps/market/download.py) | 日线按年、分钟线按 UTC 日保存 Parquet |

`schedules` 声明时间、触发的 `job` 和可选的启动任务 `on_start`。内部任务从 `steps[].settings.batch` 校验固定批次，远程任务校验调用参数，两者共用采集逻辑。Step 检查已配置的目标并选择日期，数据源负责取数，存储代码通过[文件工具](../../finance_mcp/core/files.py)加锁并原子替换文件。取消下载时，已开始的写盘操作完成后才会释放占用。

启动采集失败时，调度器记录错误并等待下一次定时触发。部分采集失败时，可查看 `metadata.completed` 和 `metadata.failures`，已发布的数据仍可读取。

原子替换的单位是单个文件。长区间的 BTC 分钟线按[历史窗口](../../finance_mcp/plugins/finance/data/market/history.py)分批保存。中断后重试同一固定区间，写入时会按 `open_time` 与已有记录合并。

## 嵌入其他应用

```python
from finance_mcp.plugins.finance.providers.market import binance, commodities
from finance_mcp.plugins.finance.providers.news import cls, rolling
```

| 调用 | 返回值 |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | 财联社的 `items` 和 `next_cursor`。起止时间需要带时区。首次使用 `cursor=None`，保存本页时一起提交游标。 |
| `await rolling.download("fed")` | 美联储当前发布窗口。传入 `"fomc_calendar"` 可读取会议日历。 |
| `await binance.current_day("BTCUSDT")` | 北京时间当天尚未收盘的日线，`closed=False`，`close` 是最新价。已收盘分钟线用 `binance.history("BTCUSDT", start, end, daily=False)`。起止时间要带时区并对齐整分钟，结束时间不含在内。查日线用 `daily=True`，起止时间对齐北京时间零点。 |
| `await commodities.spot("XAU")` | 黄金快照。金银历史日线使用 `commodities.daily`，由调用方提供每次请求前检查额度的回调。 |

## 新增数据源

上游请求和解析放在 `providers/<domain>/`，存储操作放在 `data/<domain>/store.py`。复用 `steps/` 里的操作。在插件清单列出定义新后端的模块，并把对应来源加入相关 Step 的引用。

用一个来源完成一次代码审查。对照[目录](../../finance_mcp/plugins/finance/resources/news/catalog.json)、[上游请求](../../finance_mcp/plugins/finance/providers/news/cls.py)、[注册适配器](../../finance_mcp/plugins/finance/components/news/cls.py)和[清单](../../finance_mcp/plugins/finance/plugin.yaml)。模拟一次重复轮询、一次更正和一次上游失败。调整接收时间或游标语义前，先核对[回放结果](replay.md)。

```sh
python -m pytest tests/test_providers.py tests/test_news.py tests/test_plugins.py -q
```

[开发与测试](../../CONTRIBUTING_ZH.md) · [任务参考](tools.md)
