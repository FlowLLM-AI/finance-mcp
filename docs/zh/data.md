# Tushare 组件

[English](../en/data.md)

手动请求和定时任务可能同时下载同一分区。沿着一次请求，看 Tushare 组件如何共享额度、协调写入和发布版本。

[配置文件](../../finance_mcp/builtin/config/tushare.yaml)在每个应用实例中注册一个 [Tushare 组件](../../finance_mcp/components/tushare/pro.py)。手动下载和定时采集共享请求额度，读取和校验使用同一份本地行情。查询目录只读取内置元数据。

以 `daily` 为例，先从[接口目录](../../finance_mcp/components/tushare/catalog.yaml)查请求参数，再在配置中找到手动入口 `tushare_download` 和定时入口 `tushare_daily_cron`。两种入口发布日线后，都可以用[相同的分区键读取](tushare/overview.md)。

## 绑定组件

下面是历史下载任务的配置节选。自定义 `steps` 时，给需要访问行情的 Step 指定 `refs: {tushare: default}`。

```yaml
components:
  tushare:
    default: {backend: pro}

jobs:
  tushare_download:
    exposure: tool
    effect: write
    steps: [{backend: tushare_download, refs: {tushare: default}}]
```

## 配置指数代码

在 [Tushare 预设](../../finance_mcp/builtin/config/tushare.yaml) 的 `components.tushare.default.settings.index_codes` 下修改代码，也可以在应用配置中覆盖对应列表。整组替换，修改后重启服务。

```yaml
components:
  tushare:
    default:
      backend: pro
      settings:
        index_codes:
          a_index: [000300.SH, 000905.SH]
          global: [SPX, HSI]
```

`index_daily`、`index_dailybasic` 和 `index_weight` 共用 `a_index`，`index_global` 使用 `global`。调用时可用 `params.ts_code` 临时指定代码，权重接口用 `params.index_code`。下载结果的 `empty_codes` 列出未返回数据的代码，任务成功时也应检查该字段。

## 一次下载如何执行

1. [Step](../../finance_mcp/steps/tushare/download.py) 用 `Ref(BaseTushare)` 获取组件，检查当前调用者对每个数据集的权限，并校验请求参数。
2. [历史采集](../../finance_mcp/components/tushare/collection/history.py)和[盘中采集](../../finance_mcp/components/tushare/collection/realtime.py)通过组件的 `query()` 请求数据。每次翻页和重试都计入同一账号的请求额度。
3. [Market](../../finance_mcp/components/tushare/store.py) 在 `<workspace.root>/<workspace.resource_dir>/tushare/` 下按版本保存 Parquet，将分区摘要和缺口保存在 `.state/`，详见[存储规则](tushare/storage.md)。读取和校验已有分区无需供应商令牌。

只在采集时需要 `TUSHARE_TOKEN`。`TUSHARE_RPM` 默认每分钟 300 次。同一资源目录下使用相同令牌的进程共享额度。不同工作区需分别分配额度。

## 代码分工

| 位置 | 职责 |
| --- | --- |
| [组件](../../finance_mcp/components/tushare/pro.py) | `TusharePro(BaseTushare)` 管理凭据、限额和[分页](../../finance_mcp/components/tushare/pagination/)。用 [api.py](../../finance_mcp/components/tushare/api.py)、[fields.py](../../finance_mcp/components/tushare/fields.py) 和 [catalog.yaml](../../finance_mcp/components/tushare/catalog.yaml) 定义请求 |
| [调度](../../finance_mcp/components/tushare/collection/schedule.py) | 过滤候选时点、选择各市场日期、在每页请求与重试前检查盘中保护 |
| [基础 Step](../../finance_mcp/steps/tushare/base.py) 和 [查询](../../finance_mcp/steps/tushare/query.py) | 校验权限、请求模型和分区，提供接口清单、读取与校验 |
| [离线](../../finance_mcp/components/tushare/collection/history.py) 和 [实时](../../finance_mcp/components/tushare/collection/realtime.py) | 选择范围、重试和发布，按[分钟网格](../../finance_mcp/components/tushare/quality/minutes.py)检查历史完整性 |
| [独立代理](../../scripts/tushare_proxy.py) | 在单独进程中转发请求，服务通过环境变量选择地址 |

添加接口时同步核对 [CSV](../data/tushare.csv)、配置与[测试](../../tests/test_tushare.py)。[数据指南](tushare/overview.md)列出仓库与网站共用的文档。

[任务与调度](tools.md) · [应用架构](architecture.md) · [文档首页](index.md)
