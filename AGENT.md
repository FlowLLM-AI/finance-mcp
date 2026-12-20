# Finance MCP development guide

One place for AI agents to find financial data, manage downloads and check how to use each dataset.

Keep one repository, distribution and CLI named `finance-mcp`. The Python package is `finance_mcp`. Start with the [architecture](docs/en/architecture.md), [job reference](docs/en/tools.md) and [contribution guide](CONTRIBUTING.md). Verify behavior against the current checkout and preserve unrelated work.

## Follow the request

- [FinanceMcpApp](finance_mcp/app.py) extends FlowLLM. The framework owns CLI, HTTP, MCP, SDK dispatch, access, scheduling and worker lifecycle. Keep source logic in the application.
- Define explicit request models. Register implementations with `@register`, export them through package `__all__` and select them in the [default configuration](finance_mcp/builtin/config/default.yaml) or a registered preset. Enable built-in collection schedules, skip sources that lack required credentials and test access with and without tokens.
- Share the download Step between direct jobs, `init_steps` and `cron_steps`. Keep provider calls inside `download()` and scope checks, range selection and writes in `execute()`. Validate targets before I/O. Use [file helpers](finance_mcp/utils/files.py) for locking and replacement.
- Preserve CLS IDs and row positions across edits. Only named consumers advance a daily cursor. Binance files hold closed one-minute candles by symbol and UTC day. Keep overlap counts distinct from new records.

## Keep extensions separate

Share Tushare provider access and local storage through the [Tushare component](docs/en/data.md). Keep caller authorization in each Step. Publish complete, validated partitions before updating the current revision. Keep snapshot reads independent of FlowLLM startup and HTTP clients.

## Deliver changes

- Use English for implementation, comments, docstrings, defaults and errors. Keep this file English-only. Pair the root README and contribution pages with `_ZH.md` translations. Mirror `docs/en/` and `docs/zh/` with reciprocal links and matching examples.
- Keep the [bundled skill](finance_mcp/builtin/skills/finance-mcp/SKILL.md) and its field notes together. The root `skills/` is a symlink. Write generated deployment guides to a separate workspace path.
- Run focused tests in temporary workspaces with synthetic fixtures, then run `python -m pyright` and `pre-commit run --all-files`. For documentation, run `npm run build --prefix website` and `npm test --prefix website`.
- Verify cursor continuity across a worker restart for lifecycle changes. Check installed resources outside the checkout for package changes. Report verification limits and exclude secrets, raw downloads, logs, caches and builds.
