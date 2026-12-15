# 代码目录与导入路径

[English](../en/layout.md)

[应用入口](../../finance_mcp/app.py)负责装配服务。[数据层](../../finance_mcp/data/)也可以在宿主进程里单独使用。

## 包结构

```text
finance_mcp/
├── __init__.py
├── __main__.py
├── _version.py
├── py.typed
├── app.py
├── registry.py
├── builtin/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── default.yaml
│   │   └── collection.yaml
│   ├── skill/
│   │   └── zh.yaml
│   └── experience/
│       └── tushare/
│           ├── README.md
│           └── README_ZH.md
├── data/
│   ├── __init__.py
│   ├── identity.py
│   ├── windows.py
│   ├── models.py
│   ├── ports.py
│   ├── base.py
│   ├── checkpoint.py
│   ├── cleanup.py
│   └── delivery.py
├── providers/
│   ├── __init__.py
│   ├── http.py
│   ├── tushare.py
│   └── market.py
├── connectors/
│   ├── __init__.py
│   ├── tushare_daily.py
│   ├── cls_news.py
│   └── market_bars.py
├── components/
│   ├── __init__.py
│   ├── connector.py
│   ├── storage.py
│   ├── journal.py
│   ├── inbox.py
│   └── search/
│       ├── __init__.py
│       ├── base.py
│       └── dashscope.py
└── steps/
    ├── __init__.py
    ├── query.py
    ├── notes.py
    ├── collect.py
    ├── cleanup.py
    └── events.py
```

ReMe 的 `ReMeStorageOp`、`ReMeRunStore`、`ContextAgentHook` 和会话监听器在 ReMe 侧实现。Finance MCP 不依赖 ReMe。小红书等后续来源按插件交付，无需修改基类或核心 Job。

### 公开导入路径

`finance_mcp.data` 可以单独导入。只有访问 `FinanceMcpApp` 或直接导入应用模块时，才加载完整应用。ReMe 可在自己的进程里实现存储和通知接口。

每个包的 `__all__` 列出完整公开接口。[导入测试](../../tests/unit/test_exports.py)检查名称能否解析及注册结果。

| 导入路径 | 用途 | 常用导出 |
| --- | --- | --- |
| `finance_mcp` | 嵌入完整应用 | `FinanceMcpApp`、`__version__` |
| `finance_mcp.data` | 复用采集协议与存储接口 | `BaseDataConnector`、`ResourceKey`、`CollectRequest`、`Window`、`Page`、`Ports`、`StorageOp`、`RunStore`、`EventHook` |
| `finance_mcp.connectors` | 选择采集来源 | `ClsNewsConnector`、`TushareDailyConnector`、`MarketBarsConnector` |
| `finance_mcp.providers` | 访问上游接口 | `Tushare`、`Binance`、`ProviderError` |
| `finance_mcp.components` | 绑定来源和本地存储 | `ConnectorComponent`、`Provider`、`LocalStorageOp`、`JournalRunStore`、`InboxHook` |
| `finance_mcp.components.search` | 即时搜索 | `BaseSearch`、`DashscopeSearch` |
| `finance_mcp.steps` | 注册查询、采集和投递步骤 | `DataReadStep`、`CollectStep`、`DeliverEventsStep`、`CleanupStep` |
| `finance_mcp.builtin` | 引用应用预设 | `DEFAULT`、`COLLECTION` |
| `finance_mcp.builtin.config` | 定位内置配置 | `DEFAULT`、`COLLECTION` |

## 验证

按[开发与验证](development.md)构建安装包。检查配置、类型标记和双语经验是否齐全。[数据协议测试](../../tests/unit/test_data.py)覆盖页提交和清理，[来源测试](../../tests/unit/test_sources.py)覆盖时间窗口和缺口，[进程测试](../../tests/integration/test_collection.py)在第二页中断采集并验证重启恢复。真实账号权限与实际历史覆盖范围需单独核实。
