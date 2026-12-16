# Finance MCP development conventions

[中文](AGENT_ZH.md) · [README](README.md)

Read the [architecture](docs/en/architecture.md), [data contract](docs/en/data.md) and [package layout](docs/en/layout.md). The repository, distribution and command are `finance-mcp`. The import name is `finance_mcp`. Verify the installed versions and preserve unrelated changes.

1. Extend `flowllm.Application`. Use `Component → Step → Job → HTTP / MCP / CLI / SDK`. Mark implementations with `@register`, then export them in `components.__all__` or `steps.__all__`. Reuse FlowLLM for service hosting, daemon supervision, scheduling, plugins and logging.
2. Run downloads inside the calling process. Manual jobs and cron share `CollectStep`, which awaits `connector.collect` with the configured ports. Bound history batches, commit each page and resume from coverage after interruption.
3. Keep reusable interfaces under `finance_mcp.data`. Implement `fetch` for a new source and customize `plan` or `retention_for` if necessary. Share page commits, deduplication, events and safe cleanup. The source never chooses a local path or recipient.
4. Distinguish source identity, source revision, storage version, committed coverage and delivery receipt. Keep backfill separate from live progress. Report unverified intervals as gaps. Every accepted run needs final metadata and a retryable event.
5. Inject `StorageOp`, `RunStore`, `EventHook` and the outer logger. Keep ReMe-specific policy in ReMe. Preserve host grants and protect originals and unknown files.
6. Remove obsolete workflows and execution strings. Use temporary workspaces and synthetic fixtures. Exclude credentials, downloaded data, logs, caches and build output.
7. Run focused and full tests. Exercise replay after interruption, replacement of a real worker during collection and installation from matching wheel and source artifacts. Document the verification boundary.
8. Use English for code, comments, docstrings, configuration hints and default messages. Keep Chinese skill text in `builtin/skill/zh.yaml`. Keep matching pages in `docs/en` and `docs/zh`. Root documents and bundled notes use the `_ZH.md` suffix. Link counterparts in both directions. Keep source data in its original language. Notes default to English.
9. Declare public exports in each package's `__all__`. Use public imports across projects. Keep `finance_mcp.data` importable without loading the application, FlowLLM or network clients.
