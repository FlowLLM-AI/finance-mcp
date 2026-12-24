# 快速开始

[English](../en/quickstart.md)

在仓库根目录安装，启动本地服务，然后查询新闻目录。即使还没有下载到快讯，这条查询也能成功。

在 Linux 或 macOS 上打开两个终端，使用同一个 Python 3.11+ 环境。**第一次只需运行每一步的第一个代码块。** 启动服务会联网采集并写入工作区。已配置的供应商账号会消耗额度。

## 1. 在仓库根目录安装 Finance MCP

<!-- example setup -->

```sh
python -m pip install .
```

<details>
<summary>还没下载源码，或想使用虚拟环境？</summary>

也可以按需选择下表中的一种安装方式。

| 场景 | 安装命令 | 说明 |
| --- | --- | --- |
| 新建虚拟环境 | `python3 -m venv .venv && source .venv/bin/activate && python -m pip install .` | 终端 B 也要在同一目录执行 `source .venv/bin/activate` |
| 已安装 uv | `uv pip install .` | 在已激活的虚拟环境中安装 |
| 从 GitHub 安装源码 | `git clone https://github.com/FlowLLM-AI/finance-mcp.git && cd finance-mcp && pip install -e .` | `-e` 表示可编辑安装，修改 Python 源码后重启服务即可 |
| 在仓库根目录安装副本 | `pip install .` | 修改源码后需要重新安装 |
| 在仓库根目录安装开发环境 | `pip install -e '.[dev]'` | 同时安装测试、类型检查和格式化工具 |

</details>

## 2. 在终端 A 启动服务，保持运行

<!-- example start -->

```sh
finance-mcp start
```

默认地址为 `http://127.0.0.1:8080`，下面的目录和快讯查询默认无需令牌。通过服务下载、获取实时报价或读取和校验 Tushare 分区需要[服务鉴权](configuration.md)。数据保存在启动目录下的 `.finance-mcp/resource/`。首次采集在后台运行。使用默认值时，直接跳到[第 3 步](#3-在终端-b-查询来源)。

<details>
<summary>可选设置 · 修改端口、鉴权或自动下载</summary>

### 换地址、工作区或令牌

每次选一行。在终端 A 启动后，去终端 B 执行同一行的命令。要复用同一个端口或工作区，先在终端 A 按 `Ctrl+C` 停止当前服务。

| 场景 | 终端 A 启动 | 终端 B 调用 |
| --- | --- | --- |
| 显式指定默认地址 | `finance-mcp start service.host=127.0.0.1 service.port=8080` | `finance-mcp news_read source=cls limit=5` |
| 8080 已被占用 | `finance-mcp start service.port=8090` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp news_read source=cls limit=5` |
| 同时运行第二个实例 | `finance-mcp start workspace.root=.news2 service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp news_read source=cls limit=5` |
| 用 JSON 一次设置多个字段 | `finance-mcp start 'service={"host":"127.0.0.1","port":8090}'` | `FLOWLLM_URL=http://127.0.0.1:8090 finance-mcp news_read source=cls limit=5` |
| 启用令牌鉴权 | `FLOWLLM_TOKEN='<token>' finance-mcp start` | `FLOWLLM_TOKEN='<token>' finance-mcp news_read source=cls limit=5` |
| 自定义服务端令牌变量 | `NEWS_TOKEN='<token>' finance-mcp start service.token_env=NEWS_TOKEN` | `FLOWLLM_TOKEN='<token>' finance-mcp news_read source=cls limit=5` |

`FLOWLLM_URL` 填服务根地址，省略 `/jobs/news_read` 和 `/mcp`。命令前的变量只对这一次调用生效。想让后续命令都使用 8090，在终端 B 运行 `export FLOWLLM_URL=http://127.0.0.1:8090`，恢复默认时运行 `unset FLOWLLM_URL`。

鉴权示例中，用 `openssl rand -hex 32` 生成一次随机值，把两边的 `<token>` 都换成这个值。最后一行只改了服务端的变量名，客户端仍读取 `FLOWLLM_TOKEN`。跨机器访问需要鉴权，见[部署与鉴权](configuration.md)。

<details>
<summary>同时更换端口、指定工作区并启用鉴权</summary>

终端 A 在独立工作区启动服务。

```sh
FLOWLLM_TOKEN='<token>' finance-mcp start service.host=127.0.0.1 service.port=8090 workspace.root=.news2
```

终端 B 使用同一个令牌。下面的 CLI 和 HTTP 调用都从 `.news2` 读取最多 5 条快讯。

```sh
export FLOWLLM_URL=http://127.0.0.1:8090
export FLOWLLM_TOKEN='<token>'
finance-mcp news_read source=cls limit=5
curl -H "Authorization: Bearer $FLOWLLM_TOKEN" --json '{"source":"cls","limit":5}' "$FLOWLLM_URL/jobs/news_read"
```

MCP 客户端连接 `http://127.0.0.1:8090/mcp`，用同一个 Bearer 令牌调用 `news_read`，传入 `{"source":"cls","limit":5}`。第 3 步的 Python MCP 示例会直接读取上面的环境变量。

用完后，在启动目录执行 `finance-mcp daemon stop workspace.root=.news2`，再在终端 B 执行 `unset FLOWLLM_URL FLOWLLM_TOKEN`。

</details>

### 控制数据任务的访问方式

| 场景 | 终端 A 启动 | 效果 |
| --- | --- | --- |
| 隐藏下载接口 | `finance-mcp start jobs.market_download.exposure=internal` | 定时采集继续运行 |
| 只向 CLI 和 HTTP 提供行情查询 | `finance-mcp start jobs.market_read.exposure=http` | MCP 看不到 `market_read` |
| 更换 MCP 路径 | `finance-mcp start service.mcp.path=/tools` | MCP 客户端连接 `http://127.0.0.1:8080/tools` |
| 给 MCP 工具加前缀 | `finance-mcp start service.mcp.prefix=demo_` | MCP 调用 `demo_news_read`，CLI 和 HTTP 仍用 `news_read` |
| 关闭 MCP | `finance-mcp start service.mcp.enabled=false` | 仍可用 CLI 和 HTTP 调用 `news_read` |

<details>
<summary>用 YAML 保存配置，再从命令行覆盖端口</summary>

把下面的内容保存为 `app.yaml`。两个终端都从文件所在目录执行命令。

```yaml
workspace: {root: .news2}
service:
  port: 8090
  mcp:
    prefix: demo_
```

| 场景 | 终端 A 启动 | 终端 B 调用 |
| --- | --- | --- |
| 共用配置文件 | `finance-mcp start --config app.yaml` | `finance-mcp news_read source=cls --config app.yaml limit=5` |
| 临时覆盖文件中的端口 | `finance-mcp start --config app.yaml service.port=8091` | `FLOWLLM_URL=http://127.0.0.1:8091 finance-mcp news_read source=cls --config app.yaml limit=5` |

启动时，命令行参数优先于 YAML。调用时，`FLOWLLM_URL` 优先于文件中的地址。用 `finance-mcp daemon stop --config app.yaml` 停止这个工作区的服务。[更多配置项](configuration.md)

</details>

<details>
<summary>调整自动下载</summary>

[19 个定时任务](configuration.md)默认开启。启动时会先采集新闻、日历、BTC、WTI 和金银快照，并检查 BTC 缺口。金银日线需要 `GOLD_API_KEY`。Tushare 在计划时点使用 `TUSHARE_TOKEN` 对应账号的额度。缺少密钥时跳过相应采集。

用 `finance-mcp start schedules.market_spot_cron.enabled=false` 单独关闭快照。若只想执行一次本地读取，可用 `finance-mcp run news_read source=cls limit=5`。

</details>

</details>

## 3. 在终端 B 查询来源

<!-- example run -->

```sh
finance-mcp news_catalog
```

默认权限下，先看 `success` 和 `answer.cls.history` 是否都为 `true`。后者表示财联社支持补采历史。要确认已保存了哪些快讯，再执行下面的命令。

```sh
finance-mcp news_read source=cls limit=5
```

最多读取 5 条已保存的快讯。首批数据写入前，`answer.items` 为 `[]`。省略 `consumer` 时，按发布时间从新到旧查看，不改变阅读进度。指定 `consumer` 时，从最早还有未读内容的日期开始，按文件行序读取，并为每个来源保存独立进度。

连接失败时，核对终端 A 的监听端口和[终端 B 的服务地址](configuration.md)。调用成功但一直没有快讯时，查看[最近成功采集时间](news.md)。

<details>
<summary>按日期查询、记录阅读进度或导出 JSON</summary>

只想查看定义时，可以在仓库根目录单独执行以下任一条命令。不会启动常驻服务或触发定时下载。

```sh
finance-mcp run news_catalog
finance-mcp run market_catalog
finance-mcp run tushare_catalog
```

| 场景 | 命令 | 结果 |
| --- | --- | --- |
| 使用默认值 | `finance-mcp news_read source=cls` | 跨日期查看最近的最多 50 条 |
| 只看今天 | `finance-mcp news_read source=cls days=1 limit=5` | 最近 5 条当日快讯，按北京时间计算 |
| 指定日期范围 | `finance-mcp news_read source=cls start=2026-01-01 end=2026-01-03 limit=10` | 查看北京时间 1 月 1 日和 2 日的最多 10 条 |
| 记住阅读进度 | `finance-mcp news_read source=cls consumer=desk limit=5` | 重复执行会接着上次的位置读 |
| 自行保存进度 | `finance-mcp news_read source=cls 'cursor=""' limit=5` | 处理成功后保存 `next_cursor` |
| 换一个读者查询 | `finance-mcp news_read source=cls 'consumer=News Team' limit=5` | 名字带空格时加引号，各读者的进度独立 |
| 保存查询结果 | `finance-mcp news_read source=cls limit=5 --output news.json` | 客户端把包含 `items` 的对象写入文件，`answer` 返回 `news.json` |
| 不启动服务，直接读取一次 | `finance-mcp run news_read source=cls limit=5` | 读取当前目录的默认工作区后退出 |
| 指定本地工作区并导出 | `finance-mcp run news_read --config app.yaml source=cls limit=5 --output news.json` | 从 `.news2` 读取，写入 `news.json` |

`limit` 是正整数。`days` 可取 1 到 3660，包含今天。`start` 和 `end` 必须成对提供，包含起始日、排除结束日，不能与 `days` 混用。`consumer` 长度为 1 到 128 个字符。详见[快讯排序与阅读进度](news.md)和[参数参考](tools.md)。

</details>

<details>
<summary>查看新工作区的响应节选</summary>

<!-- example response -->

```json
{
  "success": true,
  "answer": { "items": [] },
  "metadata": { "job": "news_read" }
}
```

</details>

<details>
<summary>用 CLI、HTTP、MCP 或 Python 读取同一批快讯</summary>

### 四种接入方式

四个示例都读取最多 5 条已保存的快讯，保留阅读进度。CLI 和 HTTP 返回完整 JSON，快讯在 `answer.items` 中。MCP 和 Python SDK 示例直接打印 `answer`，新工作区会显示 `{'items': []}`。

以下示例使用第 2 步的默认配置。CLI、HTTP 和 MCP 连接终端 A 的服务。

#### CLI

```sh
finance-mcp news_read source=cls limit=5
```

#### HTTP

开启鉴权时，给 `curl` 加上 `-H "Authorization: Bearer $FLOWLLM_TOKEN"`。

```sh
curl --json '{"source":"cls","limit":5}' \
  "${FLOWLLM_URL:-http://127.0.0.1:8080}/jobs/news_read"
```

#### MCP

通过 Streamable HTTP 调用 `news_read`。已有 MCP 客户端时，直接传入 `{"source":"cls","limit":5}` 即可。

```python
import asyncio
import os
from fastmcp import Client

async def main():
    url = os.getenv("FLOWLLM_URL") or "http://127.0.0.1:8080"
    token = os.getenv("FLOWLLM_TOKEN") or None
    async with Client(url.rstrip("/") + "/mcp", auth=token) as client:
        result = await client.call_tool("news_read", {"source": "cls", "limit": 5})
        print(result.structured_content["answer"])

asyncio.run(main())
```

#### Python SDK

在 Python 进程内直接调用，无需启动服务或配置 token。在服务启动目录运行，读取同一份 `.finance-mcp/` 数据。

```python
import asyncio
from finance_mcp import FinanceMcpApp

async def main():
    async with FinanceMcpApp() as app:
        result = await app.call("news_read", source="cls", limit=5)
        print(result.answer)

asyncio.run(main())
```

[接口参数与更多示例](api.md) · [启动参数与鉴权示例](configuration.md)

</details>

<details>
<summary>手动下载并检查缺口（会联网）</summary>

### 下载新闻和行情

在服务启动目录执行以下本地命令。远程下载需开启鉴权，并将命令中的 `run` 去掉。

| 场景 | 命令 | 范围 |
| --- | --- | --- |
| 更新快讯 | `finance-mcp run news_download 'sources=["cls"]'` | 首次下载最近 24 小时，以后增量更新 |
| 刷新最近几天的快讯 | `finance-mcp run news_download 'sources=["cls"]' days=2` | 北京时间昨天和今天 |
| 按日期刷新快讯 | `finance-mcp run news_download 'sources=["cls"]' start=2026-01-01 end=2026-01-02` | 北京时间 1 月 1 日 |
| 更新默认交易对 | `finance-mcp run market_download 'datasets=["binance_1min"]'` | BTCUSDT 首次下载最近 24 小时，以后增量更新 |
| 指定交易对和天数 | `finance-mcp run market_download 'datasets=["binance_1min"]' 'symbols=["BTCUSDT"]' days=1` | 最近 24 小时已收盘的 1 分钟 K 线 |
| 按 UTC 日期下载 | `finance-mcp run market_download 'datasets=["binance_1min"]' 'symbols=["ETHUSDT"]' start=2026-01-01 end=2026-01-02` | UTC 1 月 1 日的 ETHUSDT 分钟线 |
| 下载日线 | `finance-mcp run market_download 'datasets=["binance_daily"]' days=7` | 最近 7 个完整的北京时间自然日 |

快讯下载返回新增、更新和未变化的条数。K 线下载返回行数和改写的文件路径。下面以 `BTCUSDT`、`days=1` 和默认工作区为例。

### 核对结果

先检查 `success`。失败时看 `metadata.error`。完整 24 小时的 BTC 分钟线应返回 `answer[0].rows = 1440`，含重叠行。`answer[0].files` 相对 `resource/market/`。用以下命令读已收盘日线，检查分钟缺口。

```sh
finance-mcp market_read dataset=binance_daily symbol=BTCUSDT days=7
finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT days=1
```

</details>

<details>
<summary>为 Agent 生成 Skill</summary>

### 生成 Skill，接入 Agent

保持服务运行，在终端 B 执行以下命令。将 `.finance-mcp/generated-skills/finance-mcp/` 目录放入 Agent 的技能目录，并为它配置 CLI 或 MCP 访问权限。

<!-- example skill -->

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

> 下载最新的财联社快讯，摘要最近 5 条，附上发布时间和原文链接。保留我的阅读进度。

生成的指南列出当前身份可用的命令和对应的 MCP 工具。需要了解数据修订、阅读进度和跨日读取时，参阅[数据使用经验](field-notes.md)。保留阅读进度时应省略 `consumer`。

</details>

### 查看状态与停止

在服务启动目录执行。自定义工作区时加上相同的 `workspace.root=…`。

```sh
finance-mcp daemon status
finance-mcp daemon stop
```

[四种接入方式](api.md) · [生成 Skill](agents.md) · [文档首页](index.md)
