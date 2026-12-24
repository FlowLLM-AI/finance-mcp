# Finance MCP development guide

A unified financial data infrastructure for AI agents.

Keep one repository, distribution and CLI named `finance-mcp`. The Python package is `finance_mcp`. Start with the [architecture](docs/en/architecture.md), [job reference](docs/en/tools.md) and [contribution guide](CONTRIBUTING.md). Verify behavior against the current checkout and preserve unrelated work.

## Design around the data

Start with what an agent needs to discover, download, verify and read. Document the source, units, time zone, revision rules and limits. Reuse the existing news, market or Tushare operations when a new source fits their contract.

[FinanceMcpApp](finance_mcp/app.py) assembles the application. FlowLLM handles CLI, HTTP, MCP and SDK dispatch, authentication, scheduling and worker lifecycle. Keep one implementation of each operation across these entry points.

## Choose where code belongs

| Question | Owner | Examples |
| --- | --- | --- |
| What runs, when, and who can invoke it? | [Jobs and presets](finance_mcp/builtin/config/) | Bind Steps, declare service access and configure schedules. |
| What should happen for this caller and request? | [Steps](finance_mcp/steps/) | Validate inputs, authorize targets, select windows, coordinate reads and writes, and report results or partial failures. |
| How does a provider or dataset work across requests? | [Components](finance_mcp/components/) | Fetch and normalize upstream data, enforce provider quotas, merge revisions, publish partitions and check coverage. |
| Can the code work without knowing the provider or dataset? | [Utilities](finance_mcp/utils/) | HTTP retries, time zones, file locks and atomic replacement. |

Use one package per domain under both `components/` and `steps/`. The only Python file directly in either directory is `__init__.py`. Keep initializers limited to exports and lazy imports. Put shared Step behavior in [steps/shared](finance_mcp/steps/shared/) and generic file, HTTP and time helpers in [utils](finance_mcp/utils/).

Keep dependencies pointing from Steps to components to utilities. Keep helpers that interpret `ctx.caller`, `ctx.execution` or `ctx.response` with the Steps. Pass explicit values into reusable data code. Keep provider access separate from archive access so either can be used independently.

Use plain Python modules for reusable functions and stores such as [Archive](finance_mcp/components/news/store.py) and [Series](finance_mcp/components/market/store.py). For news and market sources, keep standalone code in `providers/` and registered implementations in `backends/`. Define the contract in the domain's `base.py`. Export implementations in the discovery module's `__all__` and bind instances in [default.yaml](finance_mcp/builtin/config/default.yaml). Tushare Steps use `Ref(BaseTushare)` with [TusharePro](finance_mcp/components/tushare/pro.py) selected in the preset.

## Share provider code across applications

Put provider requests, parsing and validation beside the domain they serve. Keep embedded imports independent of FlowLLM, workspace creation and local storage. The host decides when to poll and when to persist results.

- **News and calendars** use [CLS](finance_mcp/components/news/providers/cls.py) for time ranges and live changes, and [rolling](finance_mcp/components/news/providers/rolling.py) for current news and calendar windows. [NewsDownload](finance_mcp/steps/news/download.py) saves records through `Archive`. The `news_read` Job reads the local archive.
- **Market** uses [Binance](finance_mcp/components/market/providers/binance.py) and [commodities](finance_mcp/components/market/providers/commodities.py) for in-memory prices. [MarketDownload](finance_mcp/steps/market/download.py) coordinates publication through `Series` and [coverage checks](finance_mcp/components/market/coverage.py).
- **Finance Watch** imports providers directly. For example, `cls.read_changes` returns items and a candidate cursor. Watch commits them together through ReMe's configured backend. It does not invoke Finance MCP Jobs or read their workspace.

Share the [market catalog](finance_mcp/components/market/catalog.json) and [news catalog](finance_mcp/components/news/catalog.json) with the [website](website/sources.mjs). Tushare retains its own [catalog](finance_mcp/components/tushare/catalog.yaml), quotas and storage. When provider contracts change, update embedded callers, package resources, tests and guides together.

## Preserve download and read semantics

- Use explicit request models. Validate targets and caller permissions before I/O. Share download logic across direct Jobs and scheduled Steps. Declare timing and optional `init_job` in `schedules` and validate fixed batches with Step settings. Keep built-in schedules enabled and skip credential-dependent collection when credentials are missing. Test access with and without tokens.
- In a download Step, authorize the entire batch before fetching. Let the component own partition claims, checkpoints and publication. Wait for in-flight writes before releasing a claim. Use [file helpers](finance_mcp/utils/files.py) for locking and atomic replacement. Count overlapping records separately from new records.
- Preserve CLS IDs and row positions across edits. Only named consumers advance a stored daily cursor. Keep open Binance bars out of history. Partition minutes by UTC day and use Beijing time for official daily bars.
- Publish validated Tushare partitions before updating the current revision. Keep [snapshot reads](docs/en/data.md) independent of FlowLLM startup and HTTP clients.

## Deliver changes

- Use English for implementation, comments, docstrings, defaults and errors. Keep this file English-only. Pair the root README and contribution pages with `_ZH.md` translations. Mirror `docs/en/` and `docs/zh/` with reciprocal links and matching examples.
- Keep the [English](finance_mcp/builtin/skills/finance-mcp/SKILL.md) and [Chinese](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) bundled skills self-contained and in sync. Both install as `finance-mcp/SKILL.md`. Lead with CLI calls and include one MCP mapping. Keep only `SKILL.md` in each skill directory. For generated guides, maintain `description` and `description_zh` together on each public job and put the local introductions in `skill.templates`. Maintain data interpretation notes in the bilingual source guides under `docs/`. The root `skills/` is a symlink. Write generated deployment guides to a separate workspace path.
- Run focused tests in temporary workspaces with synthetic fixtures, then run `python -m pyright` and `pre-commit run --all-files`. For documentation, run `npm run build --prefix website` and `npm test --prefix website`.
- Verify cursor continuity across a worker restart for lifecycle changes. Check installed resources outside the checkout for package changes. Report verification limits and exclude secrets, raw downloads, logs, caches and builds.
