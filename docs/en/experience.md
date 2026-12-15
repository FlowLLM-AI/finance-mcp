# Data and usage notes

[中文](../zh/experience.md)

[Contribution guide](../../CONTRIBUTING.md) · [Sources](sources.md) · [Data protocol](data.md)

## Contributing

Store provider-wide notes at `finance_mcp/builtin/experience/<provider>/README.md`. Store endpoint-specific notes alongside them, for example `daily.md`. Use `README_ZH.md` and `daily_ZH.md` for Chinese. Link both directions. A record should explain the observation, affected range, evidence, workaround and unresolved limits. Never invent missing data. Start with the [Tushare page](../../finance_mcp/builtin/experience/tushare/README.md).

The distribution ships the Markdown files. Adding a note for a configured dataset requires no new job. Keep authorization details, API tokens, large caches and restricted records out of the documents.

## Agent workflow

| Stage | Tool and request | What to inspect |
| --- | --- | --- |
| Discover | `data_notes` with `{}` | Visible connectors, providers, datasets and availability of notes |
| Read first | `data_notes` with `{"provider":"tushare","dataset":"daily"}` | Provider README followed by any specific dataset note |
| Choose Chinese | Add `"language":"zh"` | Chinese file where available, otherwise the English file. Each item identifies its actual language |
| Select data | `data_list` with `{"connector":"daily"}` | Coverage, pagination and resource version keys |
| Read data | `data_read` with a returned key | Verified content, source version and `metadata.notes` |

`metadata.notes` contains arguments for another notes request. For example, daily data identifies `{"provider":"tushare","dataset":"daily"}`. Missing notes do not invalidate a dataset. Notes supplement the provider contract and actual coverage. The reader can only request registered providers and datasets within its scope.

```sh
finance-mcp start job=data_notes provider=tushare
finance-mcp start job=data_notes provider=tushare language=zh
```
