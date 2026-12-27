# 应用架构

[English](../en/architecture.md)

从上游响应追到本地读取，先确定谁负责调度和存储。服务模式和嵌入模式复用取数函数，数据归各自的应用管理。

[FinanceMcpApp](../../finance_mcp/core/application.py) 继承 `reme.app.Application`。应用名 `finance-mcp` 对应插件入口组 `finance_mcp.plugins`。[默认配置](../../finance_mcp/builtin/config/default.yaml) 启用全部三个金融插件。用 `finance-mcp config check 'plugins=["finance-news"]'` 可单独检查新闻插件，检查时不会启动采集。

运行 `finance-mcp start` 后，远程 CLI、HTTP 和 MCP 共用服务端工作区。Python SDK 和 `run …` 在当前进程执行。四种入口都由 Job 定义工作内容，再由 Step 校验参数并读写数据。

| 想改变什么 | 从哪里开始 |
| --- | --- |
| 哪些任务可见、何时运行 | [插件清单](../../finance_mcp/plugins/) |
| 可用的来源和日期范围 | 任务对应的 [Step](../../finance_mcp/plugins/news/steps/) |
| 如何解析上游结果、如何发布分区 | 对应领域的[来源](../../finance_mcp/plugins/news/providers/)和[存储](../../finance_mcp/plugins/news/data/) |

## 谁负责存储？

![服务模式和嵌入模式的数据归属](../figure/embedded.svg)

嵌入式应用可以直接调用[新闻](../../finance_mcp/plugins/news/providers/)和[行情](../../finance_mcp/plugins/market/providers/)采集函数，自行调度、去重并保存结果。ReMe 的可选插件 Auto Finance 自带采集实现，游标保存在 ReMe 中，无需安装 Finance MCP 或共享工作区。

## 组件怎么选

`components/base.py` 定义一类数据源的接口。配置把实例名对应到具体实现。例如美联储和欧洲央行各有一个实例，两者共用 [RssNews](../../finance_mcp/plugins/news/components/rolling.py)，各自保存采集进度。若两个插件都有名为 `fed` 的组件，引用时使用全名 `finance-news.fed`，数据源和归档仍用 `fed`。同一 Step 里每个数据源只绑定一次。

```yaml
components:
  news:
    fed:
      backend: rss
    ecb:
      backend: rss
```

新闻和行情的 Step 声明 `Ref(BaseNews, many=True)` 或 `Ref(BaseMarket, many=True)`，清单列出绑定的来源。取数前先检查整批请求的来源、区间和标的。Tushare 通过 `Ref(BaseTushare)` 注入默认的 [TusharePro](../../finance_mcp/plugins/tushare/components/pro.py) 实例。

托管的 Tushare 账号将额度和请求记录保存在 `<workspace>/<resource_dir>/tushare`。独立创建账号时，用 `TusharePro(store=Market(account_dir))` 明确指定目录。先启动实例，再通过 `FinanceMcpApp(borrowed={"tushare": {"default": provider}})` 借用。多个应用共用该账号的额度，各自在自己的工作区读写数据分区。宿主负责关闭实例。

| 位置 | 负责什么 |
| --- | --- |
| 新闻和行情的 `providers/` | 直接请求和解析上游数据，可在其他应用独立使用 |
| 新闻和行情的 `components/` | 实现基类，接入配置和共享资源 |
| 各领域的 `data/store.py` | 存储、读取和恢复本地数据 |
| Tushare 的 [collection](../../finance_mcp/plugins/tushare/collection/) 和 [pagination](../../finance_mcp/plugins/tushare/pagination/) | 安排分区、恢复下载、检查分页边界并发布版本 |
| Tushare 的 [query](../../finance_mcp/plugins/tushare/query/)、[quality](../../finance_mcp/plugins/tushare/quality/) 和 [audit](../../finance_mcp/plugins/tushare/audit/) | 读取已发布的视图，复用完整性检查，生成只读巡检报告 |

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

1. [default.yaml](../../finance_mcp/builtin/config/default.yaml) 选择插件。[新闻插件清单](../../finance_mcp/plugins/news/plugin.yaml) 列出直接定义 `@register` 类的模块，并把 `news_read` 绑定到 `NewsRead`。
2. [NewsRead](../../finance_mcp/plugins/news/steps/query.py) 从 `ctx.request` 读取校验后的 `NewsQuery`。存储层按新闻选取一个可见版本。只有 `news_read_changes` 的具名读者模式会更新 `cursors.json`。
3. Step 返回含 `items` 的字典。框架将它放入 `answer`，并附上 `success` 和 `metadata`。

## 跟踪一次下载

| 任务 | Step | 文件与合并依据 |
| --- | --- | --- |
| `news_download`、`news_poll_cron` | [NewsDownload](../../finance_mcp/plugins/news/steps/download.py) | 按北京时间收到日期追加版本 |
| `market_download`、`market_minutes_cron` | [MarketDownload](../../finance_mcp/plugins/market/steps/download.py) | 日线按年、分钟线按 UTC 日保存 Parquet |

`schedules` 声明时间、触发的 `job` 和可选的启动任务 `on_start`。内部任务从 `steps[].settings.batch` 校验固定批次，远程任务校验调用参数，两者共用采集逻辑。Step 检查已配置的目标并选择日期，数据源负责取数，存储代码通过[文件工具](../../finance_mcp/core/files.py)加锁并原子替换文件。取消下载时，已开始的写盘操作完成后才会释放占用。

启动采集失败时，调度器记录错误并等待下一次定时触发。部分采集失败时，可查看 `metadata.completed` 和 `metadata.failures`，已发布的数据仍可读取。

每次原子替换只涉及一个文件。长区间 K 线按每批最多 7 天保存。中途打断后，可再次下载同一固定区间，写入时会和已有记录合并。

## 嵌入其他应用

```python
from finance_mcp.plugins.market.providers import binance, commodities
from finance_mcp.plugins.news.providers import cls, rolling
```

| 调用 | 返回值 |
| --- | --- |
| `await cls.read_changes(start=start, end=end, cursor=cursor, limit=20)` | 财联社的 `items` 和 `next_cursor`。起止时间需要带时区。首次使用 `cursor=None`，保存本页时一起提交游标。 |
| `await rolling.download("fed")` | 美联储当前发布窗口。传入 `"fomc_calendar"` 可读取会议日历。 |
| `await binance.current_day("BTCUSDT")` | 北京时间当天尚未收盘的日线，`closed=False`，`close` 是最新价。已收盘分钟线用 `binance.history("BTCUSDT", start, end, daily=False)`。起止时间要带时区并对齐整分钟，结束时间不含在内。查日线用 `daily=True`，起止时间对齐北京时间零点。 |
| `await commodities.spot("XAU")` | 黄金快照。金银历史日线使用 `commodities.daily`，由调用方提供每次请求前检查额度的回调。 |

## 新增数据源

请求和解析放在 `providers/`，存储操作放在对应的 `data/store.py`。复用 `steps/` 里的操作。在插件清单列出定义新后端的模块，并把对应来源加入相关 Step 的引用。

用一个来源完成一次代码审查。对照[目录](../../finance_mcp/plugins/news/resources/catalog.json)、[上游请求](../../finance_mcp/plugins/news/providers/cls.py)、[注册适配器](../../finance_mcp/plugins/news/components/cls.py)和[清单](../../finance_mcp/plugins/news/plugin.yaml)。模拟一次重复轮询、一次更正和一次上游失败。调整接收时间或游标语义前，先核对[回放结果](replay.md)。

```sh
python -m pytest tests/test_providers.py tests/test_news.py tests/test_plugins.py -q
```

[开发与测试](../../CONTRIBUTING_ZH.md) · [任务参考](tools.md) · [文档首页](index.md)
