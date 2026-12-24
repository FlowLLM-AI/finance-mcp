# Tushare component

[中文](../zh/data.md)

A manual request and a scheduled run may ask for the same partition. Follow how the Tushare component coordinates account limits, write ownership and published revisions.

The [preset](../../finance_mcp/builtin/config/tushare.yaml) registers one [Tushare component](../../finance_mcp/components/tushare/pro.py) per application instance. Manual and scheduled downloads share a rate limit. Reads and coverage checks use the same local market store. The catalog reads bundled metadata only.

To follow `daily` through the code, find its parameters in the [API catalog](../../finance_mcp/components/tushare/catalog.yaml), then locate `tushare_download` and `tushare_daily_cron` in the preset. Compare the two entry points with the [same partition read](tushare/overview.md) after publication.

## Bind the component

This excerpt shows the historical download job. When supplying custom `steps`, set `refs: {tushare: default}` on each Step that accesses market data.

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

## Choose index codes

Edit `components.tushare.default.settings.index_codes` in the [Tushare preset](../../finance_mcp/builtin/config/tushare.yaml) or override it in your application configuration. Replace a list to change the default codes for that group. Restart the service after editing.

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

`index_daily`, `index_dailybasic` and `index_weight` share `a_index`. Only `index_global` uses `global`. An explicit `params.ts_code` or `params.index_code` for weights overrides the list for one call. If a code returns no rows, the download result lists it in `empty_codes`. Check that list even when the job succeeds.

## Trace a download

1. The [Step](../../finance_mcp/steps/tushare/download.py) uses `Ref(BaseTushare)` to access the component. It checks the current caller’s permissions for every dataset and validates the request.
2. [Historical collection](../../finance_mcp/components/tushare/collection/history.py) and [live capture](../../finance_mcp/components/tushare/collection/realtime.py) use the component’s `query()` method. Each page and retry counts against the same account quota.
3. [Market](../../finance_mcp/components/tushare/store.py) writes a versioned Parquet file under `<workspace.root>/<workspace.resource_dir>/tushare/` and stores hashes under `.state/`. See [retention rules](tushare/storage.md). Reading and verifying saved partitions requires no provider token.

Only collection needs `TUSHARE_TOKEN`. The default `TUSHARE_RPM` is 300 requests per minute. Processes using the same token and resource directory share the quota. Divide it separately across workspaces.

## Responsibility by module

| Source | Responsibility |
| --- | --- |
| [Component](../../finance_mcp/components/tushare/pro.py) | `TusharePro(BaseTushare)` handles credentials, quotas and [pagination](../../finance_mcp/components/tushare/pagination/). [api.py](../../finance_mcp/components/tushare/api.py), [fields.py](../../finance_mcp/components/tushare/fields.py) and [catalog.yaml](../../finance_mcp/components/tushare/catalog.yaml) describe each request |
| [Schedule](../../finance_mcp/components/tushare/collection/schedule.py) | Filter candidate times, resolve session dates and check protected hours before pages and retries |
| [Base Step](../../finance_mcp/steps/tushare/base.py) and [queries](../../finance_mcp/steps/tushare/query.py) | Validate access and partitions, list datasets, read files and verify revisions |
| [Offline](../../finance_mcp/components/tushare/collection/history.py) and [live](../../finance_mcp/components/tushare/collection/realtime.py) | Plan, retry and publish downloads. Validate historical timestamps using [minute grids](../../finance_mcp/components/tushare/quality/minutes.py) |
| [Standalone proxy](../../scripts/tushare_proxy.py) | Forward calls independently when selected through the environment |

When adding an API, update the [CSV](../data/tushare.csv), preset and [tests](../../tests/test_tushare.py). The [guide](tushare/overview.md) is shared between the repository and website.

[Jobs and schedules](tools.md) · [Application architecture](architecture.md) · [Documentation](index.md)
