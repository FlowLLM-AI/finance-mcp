# Contributing to Finance MCP

[中文](CONTRIBUTING_ZH.md)

Contribute an API, improve a download rule or share a reproducible observation. A [field note](docs/en/field-notes.md) can help an agent avoid a data error even when no code changes.

[Open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) in English or Chinese, or send a pull request. A field note, a dataset, a documentation fix and a new download Step are all useful contributions on their own.

## Share a field note

Add the observation to the corresponding guide in both `docs/en/` and `docs/zh/`. See [news revisions](docs/en/news.md), [minute bar delays](docs/en/klines.md) and [Tushare joins](docs/en/tushare/overview.md). Link common questions from the [field notes](docs/en/field-notes.md).

- Give the observation a short heading. Name the source, fields, units, market, time zone and dates that matter.
- Describe what you observed, how you verified it and any account or version limits. Separate observations from hypotheses.
- Explain how to handle the issue and what remains uncertain. If it is fixed, add the date you checked and any historical impact.

For [Tushare cases](docs/en/tushare/pitfalls.md), replace the example ID with the next unused number. Keep existing IDs stable. Match IDs, order and API lists in both languages. The website links cases to catalog entries automatically. Keep operational logs and private paths local.

```markdown
### T00 <symptom>

`daily` · `stk_limit`

<date, sample, units, request, observation>

**<action>** <checks, decision, uncertainty>
```

Keep the CLI examples and MCP mapping in the [English](finance_mcp/builtin/skills/finance-mcp/SKILL.md) and [Chinese](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) editions in sync. Both use `name: finance-mcp`. Keep only `SKILL.md` in each directory. Write `description` and `description_zh` together in each public job’s plugin manifest.

## Contribute a dataset

Document the source, access and redistribution rights, coverage, field definitions, units, update frequency and revision policy. For large or restricted data, provide an authorized retrieval method and a small synthetic sample. Keep secrets, personal information, caches, logs and restricted records out of the repository.

## Develop a new source

Add an entry to the [market catalog](finance_mcp/plugins/market/resources/catalog.json) or the [news and calendar catalog](finance_mcp/plugins/news/resources/catalog.json). The package and website share these files. Tushare uses its own [catalog](finance_mcp/plugins/tushare/resources/catalog.yaml) and [documentation table](docs/data/tushare.csv). Edit request metadata in the catalog and run `npm run catalog --prefix website` to refresh the six derived columns in the table.

Bind the catalog name under `defaults.components` in the [news](finance_mcp/plugins/news/plugin.yaml) or [market](finance_mcp/plugins/market/plugin.yaml) manifest and add it to the Step’s `refs`. Reuse an existing backend where possible, such as `fed: {backend: rss}`. For a new protocol, implement standalone access in `providers/`, subclass `BaseNews` or `BaseMarket` next to `components/base.py`, apply `@register` and list the defining module (for example, `components.cls`) in the manifest’s `backends`.

| Item | Include in the change |
| --- | --- |
| Identity | Stable ID, English and Chinese names, provider, units, time zone and precision |
| Collection | Poll interval, supported history, credentials, quota and an enabled schedule |
| Reading | One command, response fields, storage path, missing-data behavior and a guide in both languages |
| Tests | Synthetic records for revisions, duplicates, permissions and empty data. Build the website and verify search by ID |

## Set up a development environment

Use Python 3.11+ on Linux or macOS. Run these commands from the repository root.

Import application and plugin APIs from `reme.app`. Development and release builds both install `reme-ai[core]` through [pyproject.toml](pyproject.toml). See the [FlowLLM guide](https://flowllm-ai.github.io/flowllm/) for framework examples.

If your package index lacks a compatible `reme-ai`, build and install a ReMe wheel locally first. Regular CI offers pip a wheel built from a [pinned ReMe commit](.github/actions/reme/action.yml). Release checks require the package from the index. The minimum-version job pins `reme-ai` to the lowest version allowed by the project. The wheel requests the `core` extra because pip constraints cannot include extras.

```sh
pip install -e '.[dev]'
pip check
```

| File or directory | What to change |
| --- | --- |
| [Application](finance_mcp/core/application.py) and [plugin manifests](finance_mcp/plugins/) | Backend modules, job descriptions, visibility and schedules |
| [Market](finance_mcp/plugins/market/) and [news](finance_mcp/plugins/news/) components | Fetch and normalize data in memory. Keep publication, merges and reads in each domain’s `store.py`. |
| [Source Steps](finance_mcp/plugins/) | Validate requests and configured targets, select windows and coordinate downloads and reads. |
| [File](finance_mcp/core/files.py) and [HTTP](finance_mcp/core/http.py) helpers | Locks, atomic replacement, provider errors and retries |
| [Tushare component](finance_mcp/plugins/tushare/components/pro.py) | [Shared rate limit and market storage](docs/en/data.md) |
| [Bundled Skill](finance_mcp/builtin/skills/finance-mcp/SKILL.md) | CLI workflows, operational cautions and an MCP example |

1. Follow the [application architecture](docs/en/architecture.md). Define a request model, a stable record key and time boundaries. Keep the network fetch separate from writing files.
2. Reuse existing Steps. Validate all targets before fetching or writing. Hide internal jobs with `expose: false`. Skip credentialed sources when keys are missing.
3. Cover missing pages, repeated downloads, revisions, invalid ranges and unconfigured targets. Update the [job reference](docs/en/tools.md), source guide and skill together.

## Run checks

In terminal A, run just the news plugin in a temporary directory. Disable both schedules to keep the check offline.

```sh
cd "$(mktemp -d)"
pwd
finance-mcp start 'plugins=["finance-news"]' \
  schedules.finance-news.news_poll_cron.enabled=false \
  schedules.finance-news.news_calendar_cron.enabled=false
```

In terminal B, activate the same environment and enter the printed directory. Expect an empty `items` list.

```sh
finance-mcp health_check
finance-mcp news_read source=cls limit=5
finance-mcp daemon stop
```

Return to the repository root to run these checks.

```sh
python -m pytest tests -q --cov
python .github/scripts/check_examples.py
python -m pyright
pre-commit run --all-files
```

Run `python -m pytest tests/tushare -q` for the Tushare collection, audit and publication tests. The [example checker](.github/scripts/check_examples.py) validates documented requests and deployment snippets offline. [Proxy tests](tests/test_proxy.py) forward only to an in-memory provider.

Use synthetic records for behavior tests. For cursor changes, read one article over HTTP, restart the worker and verify that the same reader gets the next article over MCP. Review any edits from the [quality checks](.github/workflows/ci-python-quality.yml).

## Preview the documentation

Keep English and Chinese README and contribution pages paired with their `_ZH.md` files. Mirror guide paths in `docs/en/` and `docs/zh/`, link the translations and keep examples in sync. The [site builder](website/build.mjs) reads these files. The [homepage](website/landing.mjs) also takes examples from the quickstart and interface guides.

Register new guides in [navigation](website/navigation.mjs) once. Edit diagrams in [the generators](website/figures/) and run `npm run figures --prefix website` from the repository root. Use English for all image text. Follow the [website guide](website/README.md) to build, test and preview both themes, phone widths and reduced motion.

The [documentation workflow](.github/workflows/ci-docs.yml) checks pull requests. The [deployment workflow](.github/workflows/deploy-docs.yml) publishes from `main`.

## Build and release

Start with an empty `dist/`. Set the Finance MCP version only in [`_version.py`](finance_mcp/_version.py). The package and runtime both read it. The archive check expects one wheel and one source archive.

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

Before publishing, pass the planned release tag to the last command with `--tag`. Pushing to `main` runs CI and deploys documentation changes. Publishing a GitHub Release starts the package release.

The [installation check](.github/scripts/check_installation.py) compares bundled modules, configuration, catalogs and both Skill editions to the checkout, then loads each plugin independently. The [release workflow](.github/workflows/release-python.yml) checks the tag, attaches the tested files to GitHub Releases and publishes stable releases to PyPI.

In the [pull request](.github/PULL_REQUEST_TEMPLATE.md), describe user-visible changes and verification, including anything you could not test. See [development conventions](AGENTS.md) and the [documentation index](docs/en/index.md).
