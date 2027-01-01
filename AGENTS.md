# Finance MCP development guide

A unified financial data infrastructure for AI agents.

Keep one repository, distribution and CLI named `finance-mcp`. The Python package is `finance_mcp`. Start with the [architecture](docs/en/architecture.md), [job reference](docs/en/tools.md) and [contribution guide](CONTRIBUTING.md). Verify behavior against the current checkout and preserve unrelated work.

## Design around the data

Start with what an agent needs to discover, download, verify and read. Document the source, units, time zone, revision rules and limits. Reuse the existing news, market or Tushare operations when a new source fits their contract.

[FinanceMcpApp](finance_mcp/core/application.py) assembles the application. `reme_app.Application` handles CLI, HTTP, MCP and SDK dispatch, authentication, scheduling and worker lifecycle. Keep one implementation of each operation across these entry points.

## Choose where code belongs

| Question | Owner | Examples |
| --- | --- | --- |
| What runs, when, and who can invoke it? | [Finance manifest](finance_mcp/plugins/finance/plugin.yaml) | Bind Steps, declare service access and configure schedules. |
| What may a caller or scheduler supply? | [Schema](finance_mcp/plugins/finance/schema/) | Validate request fields and fixed batch settings before execution. |
| What should happen for this request? | [Steps](finance_mcp/plugins/finance/steps/news/) | Declare input models, validate targets, select windows, coordinate reads and writes, and report results or partial failures. |
| How does the application access a provider? | [Components](finance_mcp/plugins/finance/components/) | Bind configured accounts, enforce quotas and call [provider adapters](finance_mcp/plugins/finance/providers/). |
| Which records are visible? | [Data](finance_mcp/plugins/finance/data/) | Publish partitions, merge revisions, update cursors and check coverage. |
| Can the code work without knowing the provider or dataset? | [Utilities](finance_mcp/core/) | HTTP retries, time zones, file locks and atomic replacement. |

Use one `finance` entry point in `finance_mcp.plugins` mapped to `finance_mcp.plugins.finance` and one `plugins/finance/plugin.yaml`. Organize by responsibility, then by domain. For example, `schema/news.py` defines inputs, `steps/news/` coordinates work and `components/news/` binds sources. Keep shared models in `schema/common.py` and shared Step behavior in `steps/base.py` and `steps/collection.py`. The `core/` package owns application setup and general utilities. Give every Python package an `__init__.py`. Keep initializers to imports and `__all__`. Use a distinct `*_step` backend for each operation.

A `DataStep` declares `input_model`, reads `ctx.request` and `ctx.execution`, and returns the result from `run`. Its shared `execute` maps storage errors. Use `ctx.values` for intermediate data and `ctx.metadata` for extra response details, such as partial download failures. Pass explicit values into reusable data code. Keep provider access separate from archive access so either can be used independently.

Use plain Python modules for reusable functions and stores such as [Archive](finance_mcp/plugins/finance/data/news/store.py) and [Series](finance_mcp/plugins/finance/data/market/store.py). For news and market sources, keep standalone code in `providers/` and registered implementations in `components/` alongside the shared contract in `base.py`. Register implementations with `@register`, list their defining modules in `backends` and bind instances in the [plugin manifest](finance_mcp/plugins/finance/plugin.yaml). Tushare collection Steps use `Ref(BaseTushare)` with [TusharePro](finance_mcp/plugins/finance/components/tushare/pro.py) selected in the plugin manifest.

## Share provider code across applications

Put provider requests, parsing and validation beside the domain they serve. Keep embedded imports independent of `reme_app`, workspace creation and local storage. The host decides when to poll and when to persist results.

- **News and calendars** use [CLS](finance_mcp/plugins/finance/providers/news/cls.py) for time ranges and live changes, and [rolling](finance_mcp/plugins/finance/providers/news/rolling.py) for current news and calendar windows. [NewsDownloadStep](finance_mcp/plugins/finance/steps/news/download.py) saves records through `Archive`. Use `news_read` for snapshots and `news_read_changes` to consume revisions using an explicit cursor or a named consumer.
- **Market** uses [Binance](finance_mcp/plugins/finance/providers/market/binance.py) and [commodities](finance_mcp/plugins/finance/providers/market/commodities.py) for in-memory prices. [MarketDownloadStep](finance_mcp/plugins/finance/steps/market/download.py) coordinates publication through `Series` and [coverage checks](finance_mcp/plugins/finance/data/market/coverage.py).

Share the [market catalog](finance_mcp/plugins/finance/resources/market/catalog.json) and [news catalog](finance_mcp/plugins/finance/resources/news/catalog.json) with the [website](website/sources.mjs). Tushare retains its own [catalog](finance_mcp/plugins/finance/resources/tushare/catalog.yaml), quotas and storage. When provider contracts change, update embedded callers, package resources, tests and guides together.

## Preserve download and read semantics

- Use explicit request models. Validate configured targets and request fields before I/O. Share download logic across direct Jobs and scheduled Steps. Declare timing and optional `on_start` in `schedules` and validate fixed batches with Step settings. Keep default schedules enabled. Use the `disabled_schedules` fixture to disable them in service tests. Skip credential-dependent collection when credentials are missing. Use `expose: false` for internal Jobs. A valid service token allows access to all exposed Jobs. Test access with and without tokens.
- In a download Step, validate the entire batch before fetching. Let the component own partition claims, checkpoints and publication. Wait for in-flight writes before releasing a claim. Use [file helpers](finance_mcp/core/files.py) for locking and atomic replacement. Count overlapping records separately from new records.
- Preserve CLS IDs and row positions across edits. Only named consumers advance a stored daily cursor. Keep open Binance bars out of history. Partition minutes by UTC day and use Beijing time for official daily bars.
- Publish validated Tushare partitions before updating the current revision. Keep [snapshot reads](docs/en/data.md) independent of application startup and HTTP clients.

## Deliver changes

- Maintain one current API across code, configuration, docs and tests. Keep changes to unrelated working files intact.
- Keep dependency versions in `pyproject.toml`. Link to it from guides instead of repeating version numbers.
- Use English for implementation, defaults and errors. Keep this file English-only.
- Write comments and docstrings in English by default, including comments in configuration files, tests, scripts and documentation examples.
- Use English for all text in images, including SVG titles, descriptions, labels, charts and badges. Apply this rule to generated images in every language edition.
- Pair the root README and contribution pages with `_ZH.md` translations. Mirror `docs/en/` and `docs/zh/` with reciprocal links and matching examples. Maintain Tushare cases only in [the Chinese handbook](docs/zh/tushare/pitfalls.md#如何更新案例). Update recurring issues under their existing ID, give new ones the next ID and let the site generate the English index.
- Keep the [English](finance_mcp/builtin/skills/finance-mcp/SKILL.md) and [Chinese](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) bundled skills self-contained and in sync. Both install as `finance-mcp/SKILL.md`. Lead with CLI calls and include one MCP mapping. Keep only `SKILL.md` in each skill directory. Maintain `description` and `description_zh` together on each public job. Maintain data interpretation notes in the bilingual source guides under `docs/`. The root `skills/` is a symlink.
- Run focused tests with synthetic data in temporary workspaces. Keep Tushare fixtures and cases in [tests/tushare](tests/tushare/). Run `python -m pytest tests -q --cov`, `python -m pyright` and `pre-commit run --all-files` before delivery.
- Check Job parameters and deployment examples with `python .github/scripts/check_examples.py`. Run `npm run build --prefix website` and `npm test --prefix website` for the bilingual site. Keep the [standalone relay](scripts/tushare_proxy.py) outside the runtime package.
- Test [local Docker](docs/en/quickstart.md#docker) with collection disabled. Derive schedule overrides from the current manifest and keep the regular CLI defaults intact.
- Verify cursor continuity across a worker restart for lifecycle changes. Check installed resources outside the checkout for package changes. Report verification limits and exclude secrets, raw downloads, logs, caches and builds.
