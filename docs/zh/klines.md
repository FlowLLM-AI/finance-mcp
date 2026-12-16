# Binance 分钟线

[English](../en/klines.md)

在终端 A [启动服务](quickstart.md) `finance-mcp start`。以下命令在终端 B 执行，使用**服务端**的工作区。本机默认无需令牌。自定义地址或启用鉴权时，请先[设置客户端环境变量](configuration.md)。

`binance_klines_download` 只保存已收盘的现货 1 分钟 K 线。下载结果列出有变化的文件。请在服务端的启动目录运行下文的 pandas 代码读取价格。

## 更新一个交易对

```sh
finance-mcp binance_klines_download
finance-mcp binance_klines_download symbol=ETHUSDT days=7
```

- 默认交易对是 `BTCUSDT`。省略日期时，新交易对首次下载最近 24 小时，后续会重复拉取最近已保存的 5 分钟，以便合并修订。
- `days=7` 获取截至当前分钟之前的 7 × 24 小时，排除还没收盘的这一分钟。
- `answer.rows` 统计下载行数，包含重叠部分。下载 6 行可能只新增 1 行。`answer.files` 仅列出改写的文件，路径相对于 `.finance-mcp/resource/binance_klines/{symbol}/`。

## 读取北京时间的一整天

文件在 UTC 零点切换，对应北京时间 08:00。要看北京时间 12 月 15 日，需取 14 日文件的最后 8 小时，加上 15 日文件的前 16 小时。

![北京时间 12 月 15 日从 UTC 14 日 16 点开始，到 UTC 15 日 16 点结束，中间在 UTC 零点切换文件。](../figure/utc-day.svg)

先下载这两个 UTC 日期，结束日不包含在内。

```sh
finance-mcp binance_klines_download symbol=BTCUSDT start=2026-12-14 end=2026-12-16
```

把时间转换为北京时间，再按日期筛选。

```python
from pathlib import Path

import pandas as pd

root = Path(".finance-mcp/resource/binance_klines/BTCUSDT/2026/12")
bars = pd.concat([pd.read_parquet(root / name) for name in ("14.parquet", "15.parquet")])
local = bars.set_index("open_time").sort_index().tz_convert("Asia/Shanghai")
day = local.loc["2026-12-15"]
print(len(day), day.index.min(), day.index.max())
```

这一天数据完整时有 1,440 行，从 00:00 到 23:59。重复下载时 `files` 可能为空，原有文件依然可以读取。

## 文件里有哪些字段

| 字段 | 含义 |
| --- | --- |
| `open_time` | UTC 开盘时间。15:57:30 查看时，最新一根已收盘的 K 线可以标为 15:56 |
| `open`、`high`、`low`、`close` | 开盘、最高、最低、收盘价，表示一单位基础资产对应多少计价资产 |
| `volume`、`quote_volume` | 分别以基础资产和计价资产统计的成交量、成交额 |
| `trade_count` | 这一分钟的成交笔数 |
| `taker_buy_volume`、`taker_buy_quote_volume` | 主动买入的成交量和成交额 |

每天的文件按 `open_time` 合并。同一分钟的时间戳标记开盘时刻，计算延迟要从这分钟结束时算到首次看到它的时候。日文件会反复改写，修改时间只能反映最后一次写入。

[分钟线使用经验](../../finance_mcp/builtin/skills/finance-mcp/references/binance_klines.md) · [任务参考](tools.md) · [文档首页](index.md)
