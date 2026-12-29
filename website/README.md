# Finance MCP documentation

[English guides](../docs/en/) and [Chinese guides](../docs/zh/) share the navigation in [navigation.mjs](navigation.mjs). The brand links to the homepage. Each tab opens its first guide. The sidebar groups, mobile menu and previous and next links follow the same order. Reordering a guide keeps its public URL.

The navigation links to `docs/{en,zh}/` and its `tushare/` subdirectory. The contribution guide and README come from the repository root, using `_ZH.md` for Chinese. The homepage uses labeled blocks from `quickstart.md` for PyPI, source installation, startup and the first query and `api.md` for the four clients. The [schedule reader](manifest.mjs) gets news, market and Tushare settings from the [Finance manifest](../finance_mcp/plugins/finance/plugin.yaml).

[The site builder](build.mjs) uses [FlowLLM’s documentation package](https://github.com/FlowLLM-AI/flowllm/tree/main/website/theme) for the layout, Markdown, navigation and search. Keep the [dataset search](assets/search.mjs), replay controls and Tushare views here. Update the exact package version and lockfile together.

## Update a guide

1. Edit both translations. Keep the language links reciprocal, the examples in sync and the heading anchors stable. Link to the Markdown source with relative paths.
2. Register each new page once in [navigation.mjs](navigation.mjs) and map it to its owning source file there. The build checks for duplicates, missing pages and broken links.
3. For diagrams, edit [art.mjs](art.mjs) or [figures/](figures/), run `npm run figures --prefix website` from the repository root and commit the generated SVGs. Keep time zones and units in the surrounding text.

The bundled [English](../finance_mcp/builtin/skills/finance-mcp/SKILL.md) and [Chinese](../finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) Skills are the installation sources. Keep `skills/` as a symlink. Check Job arguments and deployment examples from the repository root with `python .github/scripts/check_examples.py` in the [development environment](../CONTRIBUTING.md).

The [offline replay](../docs/en/replay.md) provides the expected results for the interactive cutoffs and the [README overview](figures/overview.mjs). Run its Python example in a new directory with Finance MCP installed. Compare all three results and both cursor positions. Check that a query for the previous day produces no items despite available receipt history. For the market example, compare the rolling 24-hour window with the explicit UTC dates in [the gap check](../docs/en/downloads.md). Keep SVG titles, descriptions and labels in English. Keep the canvas transparent, including the reduced-motion variants. Restrict fills to diagram elements and the brand mark. Verify labels and connectors against both light and dark backgrounds.

## Check and publish

Use Node.js 22.13 or later and run the following commands at the repository root.

```sh
npm ci --ignore-scripts --prefix website
npm run build --prefix website
npm test --prefix website
python -m http.server 4178 --bind 127.0.0.1 --directory website/dist
```

Check [English](http://127.0.0.1:4178/) and [Chinese](http://127.0.0.1:4178/zh/) at desktop and phone widths. Try the menu, a nested Tushare guide, language switching, search and figures in both themes. [Deploy / Documentation](../.github/workflows/deploy-docs.yml) builds and tests matching changes on `main` before publishing [GitHub Pages](https://flowllm-ai.github.io/finance-mcp/).
