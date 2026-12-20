# Contributing to Finance MCP

[中文](CONTRIBUTING_ZH.md)

Contribute an API, improve a download rule or share a reproducible observation. A [field note](docs/en/field-notes.md) can help an agent avoid a data error even when no code changes.

[Open an issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) in English or Chinese, or send a pull request. A field note, a dataset, a documentation fix and a new download Step are all useful contributions on their own.

## Share a field note

Edit the relevant Markdown file in the [bundled skill’s references](finance_mcp/builtin/skills/finance-mcp/references/). See the examples on [CLS revisions](finance_mcp/builtin/skills/finance-mcp/references/news.md) and [Binance time boundaries](finance_mcp/builtin/skills/finance-mcp/references/market.md). Link new files from [SKILL.md](finance_mcp/builtin/skills/finance-mcp/SKILL.md) so an agent can find them.

- Give the observation a short heading. Name the source, fields, units, market, time zone and dates that matter.
- Describe what you observed, how you verified it and any account or version limits. Separate observations from hypotheses.
- Explain how to handle the issue and what remains uncertain. If it is fixed, add the date you checked and any historical impact.

These notes ship with the skill. A deployed MCP client discovers the [jobs it can call](docs/en/agents.md). It needs the skill files to read the notes.

## Contribute a dataset

Document the source, access and redistribution rights, coverage, field definitions, units, update frequency and revision policy. For large or restricted data, provide an authorized retrieval method and a small synthetic sample. Keep secrets, personal information, caches, logs and restricted records out of the repository.

## Develop a new source

Start with an entry in the [public source definitions](finance_mcp/feeds/sources.json). The package and the website both read this file. Tushare uses its own [catalog](finance_mcp/components/tushare/catalog.yaml) and [documentation table](docs/data/tushare.csv).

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
| [Source Steps](finance_mcp/steps/) | Input models, downloads, validation, merge rules and local reads |
| [File](finance_mcp/utils/files.py) and [HTTP](finance_mcp/utils/http.py) helpers | Locks, atomic replacement, provider errors and retries |
| [Tushare component](finance_mcp/components/tushare/component.py) | [Shared rate limit and market storage](docs/en/data.md) |
| [Skill and references](finance_mcp/builtin/skills/finance-mcp/) | Agent instructions and verified source observations |

1. Follow the [application architecture](docs/en/architecture.md). Define a request model, a stable record key and time boundaries. Keep the network fetch separate from writing files.
2. Register the Step with `@register`, export it through [steps](finance_mcp/steps/__init__.py) and add its job to the defaults. Check the caller’s target before fetching or writing. Decide whether to expose the job on the local service. Enable built-in collection schedules by default. Skip credentialed sources when their keys are missing.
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

Use Node.js 22 and Python. Open `http://127.0.0.1:4178/` after building. Rebuild after edits and leave `website/dist/` out of commits.

```sh
npm ci --prefix website --ignore-scripts
npm run build --prefix website
npm test --prefix website
python -m http.server 4178 --bind 127.0.0.1 --directory website/dist
```

Check SVGs in light and dark themes, at phone width and with reduced motion. The [documentation workflow](.github/workflows/ci-docs.yml) checks pull requests. The [deployment workflow](.github/workflows/deploy-docs.yml) publishes from `main`.

## Build and release

Start with an empty `dist/`. The [version file](finance_mcp/_version.py) supplies the package, runtime and site version. The archive check expects one wheel and one source archive.

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

Before publishing, add the planned tag to the last command, for example `--tag v0.2.0`. Pushing to `main` runs CI and deploys the docs. Publishing a GitHub Release starts the package release.

The [installation check](.github/scripts/check_installation.py) compares packaged files with configuration, skill and references. The [release workflow](.github/workflows/release-python.yml) checks the tag, attaches the tested files to GitHub Releases and publishes stable releases to PyPI.

In the [pull request](.github/PULL_REQUEST_TEMPLATE.md), describe user-visible changes and verification, including anything you could not test. See [development conventions](AGENT.md) and the [documentation index](docs/en/index.md).
