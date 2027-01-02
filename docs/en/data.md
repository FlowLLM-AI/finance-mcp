# Tushare component

[中文](../zh/data.md)

A manual request and a scheduled run may ask for the same partition. Follow how the Tushare component coordinates account limits, write ownership and published revisions.

The [plugin manifest](../../finance_mcp/plugins/finance/plugin.yaml) registers one [Tushare component](../../finance_mcp/plugins/finance/components/tushare/pro.py) per application instance. Manual and scheduled downloads share a rate limit. Reads and coverage checks use the same local market store. The catalog reads bundled metadata only.

To follow `daily` through the code, find its parameters in the [API catalog](../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml), then locate `tushare_download` and `tushare_daily_cron` in the plugin manifest. Compare the two entry points with the [same partition read](tushare/overview.md) after publication.

## Bind the component

A single `Ref(BaseTushare)` resolves the default instance automatically. This excerpt comes from the plugin manifest.

```yaml
defaults:
  components:
    tushare:
      default:
        backend: pro

  jobs:
    tushare_download:
      expose: false
      steps:
        - backend: tushare_download_step
```

## Choose index codes

Override the [Tushare component settings](../../finance_mcp/plugins/finance/plugin.yaml) in your deployment file. A list replaces the configured codes in that group.

```yaml
extends:
  - default
components:
  tushare:
    default:
      settings:
        index_codes:
          a_index:
            - 000300.SH
            - 000905.SH
          global:
            - SPX
            - HSI
```

`index_daily`, `index_dailybasic` and `index_weight` share `a_index`. Only `index_global` uses `global`. An explicit `params.ts_code` or `params.index_code` for weights overrides the list for one call. If a code returns no rows, the download result lists it in `empty_codes`. Check that list even when the job succeeds.

## Trace a download

1. The [Step](../../finance_mcp/plugins/finance/steps/tushare/download.py) validates the requested datasets and uses the injected `Ref(BaseTushare)` component.
2. [Historical collection](../../finance_mcp/plugins/finance/data/tushare/collection/history.py) and [live capture](../../finance_mcp/plugins/finance/data/tushare/collection/realtime.py) use the component’s `query()` method. Each page and retry counts against the same account quota.
3. [Market](../../finance_mcp/plugins/finance/data/tushare/store.py) writes a versioned Parquet file under `<workspace.root>/<workspace.resource_dir>/tushare/` and records revision history in an adjacent JSON index. See [retention rules](tushare/storage.md). Reading and verifying saved partitions requires no provider token.

Collection requires `TUSHARE_TOKEN`. Processes using the same token and resource directory share a [request budget](tushare/limits.md). To call `query()` outside the application, use `async with TusharePro(store=Market(path)) as provider` to bind storage and manage the component lifetime. The [isolation test](../../tests/tushare/test_catalog.py) shows how the standalone component and the application use separate stores.

## Responsibility by module

| Source | Responsibility |
| --- | --- |
| [Component](../../finance_mcp/plugins/finance/components/tushare/pro.py) | `TusharePro(BaseTushare)` handles credentials, quotas and [pagination](../../finance_mcp/plugins/finance/providers/tushare/pagination/). [api.py](../../finance_mcp/plugins/finance/resources/tushare/api.py), [fields.py](../../finance_mcp/plugins/finance/resources/tushare/fields.py) and [catalog.yaml](../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml) describe each request |
| [Schedule](../../finance_mcp/plugins/finance/data/tushare/collection/schedule.py) | Filter candidate times, resolve session dates and check protected hours before pages and retries |
| [Base Step](../../finance_mcp/plugins/finance/steps/tushare/base.py) and [queries](../../finance_mcp/plugins/finance/steps/tushare/query.py) | Validate requests, datasets and partitions, list datasets, read files and verify revisions |
| [Offline](../../finance_mcp/plugins/finance/data/tushare/collection/history.py) and [live](../../finance_mcp/plugins/finance/data/tushare/collection/realtime.py) | Plan, retry and publish downloads. Validate historical timestamps using [minute grids](../../finance_mcp/plugins/finance/data/tushare/quality/minutes.py) |
| [Standalone proxy](../../scripts/tushare_proxy.py) | Forward calls independently when selected through the environment |

When adding an API, update the [CSV](../data/tushare.csv), plugin manifest and [tests](../../tests/tushare/). The [guide](tushare/overview.md) is shared between the repository and website.

[Jobs and schedules](tools.md)
