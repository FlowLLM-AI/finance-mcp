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

Keep the CLI examples and MCP mapping in the [English](finance_mcp/builtin/skills/finance-mcp/SKILL.md) and [Chinese](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) editions in sync. Both use `name: finance-mcp`. FlowLLM generates [role-specific guides](docs/en/agents.md) separately. Keep only `SKILL.md` in each skill directory. Write `description` and `description_zh` together in each public job’s configuration. Set the local introductions in `skill.templates` and shared arguments in `skill.examples` in [default.yaml](finance_mcp/builtin/config/default.yaml).

## Contribute a dataset

Document the source, access and redistribution rights, coverage, field definitions, units, update frequency and revision policy. For large or restricted data, provide an authorized retrieval method and a small synthetic sample. Keep secrets, personal information, caches, logs and restricted records out of the repository.

## Develop a new source

Add an entry to the [market catalog](finance_mcp/components/market/catalog.json) or the [news and calendar catalog](finance_mcp/components/news/catalog.json). The package and website share these files. Tushare uses its own [catalog](finance_mcp/components/tushare/catalog.yaml) and [documentation table](docs/data/tushare.csv). Edit request metadata in the catalog and run `npm run catalog --prefix website` to refresh the six derived columns in the table.

Bind the catalog name under `components.news` or `components.market` in the [defaults](finance_mcp/builtin/config/default.yaml). Reuse an existing backend where possible, such as `fed: {backend: rss}`. For a new protocol, implement standalone access in `providers/`, subclass `BaseNews` or `BaseMarket` in `backends/`, apply `@register` and export the implementation from `backends/__init__.py`.

| Item | Include in the change |
| --- | --- |
| Identity | Stable ID, English and Chinese names, provider, units, time zone and precision |
| Collection | Poll interval, supported history, credentials, quota and an enabled schedule |
| Reading | One command, response fields, storage path, missing-data behavior and a guide in both languages |
| Tests | Synthetic records for revisions, duplicates, permissions and empty data. Build the website and verify search by ID |


Use Python 3.11+ on Linux or macOS. Run these commands from the repository root.

```sh
pip install -e '.[dev]'
pip check
```

| File or directory | What to change |
| --- | --- |
| [Application](finance_mcp/app.py) and [job configuration](finance_mcp/builtin/config/default.yaml) | Registration modules, job descriptions, access and schedules |
| [Market](finance_mcp/components/market/) and [news](finance_mcp/components/news/) components | Fetch and normalize data in memory. Keep publication, merges and reads in each domain’s `store.py`. |
| [Source Steps](finance_mcp/steps/) | Validate requests, check permissions, select windows and coordinate downloads and reads. |
| [File](finance_mcp/utils/files.py) and [HTTP](finance_mcp/utils/http.py) helpers | Locks, atomic replacement, provider errors and retries |
| [Tushare component](finance_mcp/components/tushare/pro.py) | [Shared rate limit and market storage](docs/en/data.md) |
| [Bundled Skill](finance_mcp/builtin/skills/finance-mcp/SKILL.md) | CLI workflows, operational cautions and an MCP example |

1. Follow the [application architecture](docs/en/architecture.md). Define a request model, a stable record key and time boundaries. Keep the network fetch separate from writing files.
2. Reuse the domain’s existing Steps where possible. For a new operation, register the Step with `@register`, export it in the domain package’s `__all__` (see [news](finance_mcp/steps/news/__init__.py)) and add its job to the defaults. Check the caller’s target before fetching or writing. Decide whether to expose the job on the local service. Enable built-in collection schedules by default. Skip credentialed sources when their keys are missing.
3. Cover missing pages, repeated downloads, revisions, invalid ranges and unauthorized targets. Update the [job reference](docs/en/tools.md), source guide and skill together.

## Run checks

Start the service in a temporary directory in terminal A. In terminal B use the same temporary directory to verify [service calls](docs/en/api.md), stop the service and return to the repository for tests.

```sh
cd "$(mktemp -d)"
pwd
finance-mcp start
```

```sh
finance-mcp health_check
finance-mcp news_read source=cls limit=5
finance-mcp daemon stop
```

```sh
python -m pytest -q
python -m pyright
pre-commit run --all-files
```

The empty workspace should return an empty list in `answer.items`. Use synthetic records for behavior tests. For cursor changes, read one article over HTTP, restart the worker and verify that the same reader gets the next article over MCP. Review any edits from the [quality checks](.github/workflows/ci-python-quality.yml).

## Preview the documentation

Keep English and Chinese README and contribution pages paired with their `_ZH.md` files. Mirror guide paths in `docs/en/` and `docs/zh/`, link the translations and keep examples in sync. The [site builder](website/build.mjs) reads these files. The [homepage](website/landing.mjs) also takes examples from the quickstart and interface guides.

Register new guides once in the [navigation](website/navigation.mjs) and keep the [tab and sidebar map](website/README.md) current. Edit diagrams in [the figure generators](website/figures/) and run `npm run figures --prefix website`. Check the generated SVGs at phone width and in both themes.

Use Node.js 22 and Python. Open `http://127.0.0.1:4178/` after building. Rebuild after edits and leave `website/dist/` out of commits.

```sh
npm ci --prefix website --ignore-scripts
npm run build --prefix website
npm test --prefix website
python -m http.server 4178 --bind 127.0.0.1 --directory website/dist
```

Check SVGs in light and dark themes, at phone width and with reduced motion. The [documentation workflow](.github/workflows/ci-docs.yml) checks pull requests. The [deployment workflow](.github/workflows/deploy-docs.yml) publishes from `main`.

## Build and release

Start with an empty `dist/`. Set the Finance MCP version only in [`_version.py`](finance_mcp/_version.py). The package and runtime both read it. The archive check expects one wheel and one source archive.

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

Before publishing, pass the planned release tag to the last command with `--tag`. Pushing to `main` runs CI and deploys documentation changes. Publishing a GitHub Release starts the package release.

The [installation check](.github/scripts/check_installation.py) compares packaged files with the configuration, catalogs and both Skill editions. The [release workflow](.github/workflows/release-python.yml) checks the tag, attaches the tested files to GitHub Releases and publishes stable releases to PyPI.

In the [pull request](.github/PULL_REQUEST_TEMPLATE.md), describe user-visible changes and verification, including anything you could not test. See [development conventions](AGENT.md) and the [documentation index](docs/en/index.md).
