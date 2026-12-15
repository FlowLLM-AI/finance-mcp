# Development and verification

[中文](../zh/development.md)

Install the checkout with development tools. Both local tests and GitHub Actions use the released FlowLLM package.

```sh
pip install -e '.[dev]'
pip check
pre-commit run --all-files
python -m pyright
python -m pytest tests -q --cov
```

The [integration test](../../tests/integration/test_collection.py) starts a loopback provider, interrupts a collection during a worker restart and verifies recovery. Live provider credentials and data entitlements are checked separately.

## Build distributions

Use an empty `dist/` directory. [The version file](../../finance_mcp/_version.py) supplies the runtime, package and site. [CI](../../.github/workflows/unittest.yml) builds a wheel from the source archive and tests it outside the checkout.

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

## Documentation site

Edit the root README and contribution guides or the matching pages in `docs/en` and `docs/zh`. The website reads them at build time. A push to main deploys documentation changes through [GitHub Pages](../../.github/workflows/deploy-docs.yml). A stable GitHub Release separately triggers [PyPI publication](../../.github/workflows/python-publish.yml).

```sh
npm ci --ignore-scripts --prefix website
npm run build --prefix website
npm test --prefix website
```

## Clone badge

The [badge](../figure/clones.svg) shows the 14 days ending at the last refresh. Run `python .github/scripts/update_clone_badge.py` with an authorized GitHub CLI. [Scheduled updates](../../.github/workflows/clone-badge.yml) need `FINANCE_MCP_TRAFFIC_TOKEN` with read-only administration access. Without it the workflow keeps the last count.
