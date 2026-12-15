# Contribute data and field notes

[中文](CONTRIBUTING_ZH.md)

Contribute a dataset, a connector or a short note about something you observed. A useful observation can stand on its own. Readers include developers and agents choosing a dataset.

## Write a note

Add a short Markdown section to the [Tushare notes](finance_mcp/builtin/experience/tushare/README.md) or the relevant provider's folder. Use `finance_mcp/builtin/experience/<provider>/README.md` for general issues and `<dataset>.md` for a specific endpoint. For daily prices, use `daily.md` and `daily_ZH.md`.

- Identify the affected endpoint, dates, market, fields and units.
- Describe what you observed and how you verified it. Mention any relevant provider permissions or version restrictions.
- Explain the workaround and what remains unresolved. If a provider fixes the issue, add a verification date and any remaining gaps.

Keep claims tied to actual observations. Write English by default and provide a corresponding Chinese page with the `_ZH` suffix. Link the two versions. Use English for code comments and docstrings.

## Contribute data

Describe the source, license and redistribution rights, coverage, field definitions, units and refresh method. For restricted or large datasets, contribute an authorized access method or a connector and a small synthetic sample. Exclude credentials, personal data, local caches and raw data you cannot redistribute.

For implementation changes, see [development conventions](AGENT.md), the [data protocol](docs/en/data.md) and [test instructions](docs/en/development.md). Verify both language variants through `data_notes` and check the packaged resources.
