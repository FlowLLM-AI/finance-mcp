# Package layout

[中文](../zh/layout.md)

The [application](../../finance_mcp/app.py) assembles the service. The [data package](../../finance_mcp/data/) also works in a host process.

## Source tree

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

`builtin/config` contains the query defaults and the optional collection preset. Each source supplies an adapter for one upstream API. `components/connector.py` binds provider and storage factories. `data/` holds portable identity, windows, models, ports, checkpoint logic, collection, delivery and cleanup. `steps/` exposes queries, notes, inline downloads, run status, cleanup and inbox handling. Manual and scheduled collection use the same bound connector.

Host-specific authorization, session watchers and context-agent logic belong in ReMe. Future sources can register through application or plugin backends.

### Public imports

Import `finance_mcp.data` on its own to implement storage and delivery inside a host such as ReMe. Loading `FinanceMcpApp` or importing the application module brings in the full application.

Each package lists its public names in `__all__`. The [import tests](../../tests/unit/test_exports.py) check that the names resolve and the registered classes match.

| Import path | Purpose | Selected exports |
| --- | --- | --- |
| `finance_mcp` | Embed the application | `FinanceMcpApp`, `__version__` |
| `finance_mcp.data` | Reuse collection and storage contracts | `BaseDataConnector`, `ResourceKey`, `CollectRequest`, `Window`, `Page`, `Ports`, `StorageOp`, `RunStore`, `EventHook` |
| `finance_mcp.connectors` | Select a source | `ClsNewsConnector`, `TushareDailyConnector`, `MarketBarsConnector` |
| `finance_mcp.providers` | Access upstream APIs | `Tushare`, `Binance`, `ProviderError` |
| `finance_mcp.components` | Bind sources and persistence | `ConnectorComponent`, `Provider`, `LocalStorageOp`, `JournalRunStore`, `InboxHook` |
| `finance_mcp.components.search` | Search on demand | `BaseSearch`, `DashscopeSearch` |
| `finance_mcp.steps` | Register queries, collection and delivery | `DataReadStep`, `CollectStep`, `DeliverEventsStep`, `CleanupStep` |
| `finance_mcp.builtin` | Use the application presets | `DEFAULT`, `COLLECTION` |
| `finance_mcp.builtin.config` | Locate bundled YAML | `DEFAULT`, `COLLECTION` |

## Verification

Install the distribution and framework together. Inspect the wheel and source distribution for configuration, typing markers and both languages of notes. Run the [data tests](../../tests/unit/test_data.py), [source tests](../../tests/unit/test_sources.py) and [collection integration test](../../tests/integration/test_collection.py). Interrupt the second page during worker replacement. Verify the first page survives, a retry fills the gap and only one event exists per run. Validate paid-provider access and provider-specific coverage with authorized accounts before relying on live results.
