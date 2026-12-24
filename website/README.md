# Finance MCP documentation

[English guides](../docs/en/) and [Chinese guides](../docs/zh/) share the navigation in [navigation.mjs](navigation.mjs). The brand links to the homepage. Each tab opens its first guide. The sidebar groups, mobile menu and previous and next links follow the same order. Reordering a guide keeps its public URL.

| Tab | Sidebar groups | Guides in reading order |
| --- | --- | --- |
| Get started · 快速开始 | First steps / Agent integration | `index`, `quickstart` / `agents` |
| Data guides · 数据指南 | Find and verify / News and events / Market prices | `sources`, `field-notes` / `news`, `calendars` / `klines`, `commodities` |
| Tushare | First query / Markets / Collection / Storage and validation | `overview`, `catalog` / `stocks`, `etf`, `indices`, `hk`, `us-global` / `schedule`, `limits`, `realtime` / `workspace`, `storage`, `pitfalls` |
| Downloads · 下载管理 | Collection and schedules / Operations | `downloads`, `configuration` / `workspace`, `maintenance` |
| API reference · 接口参考 | Clients and parameters | `api`, `tools` |
| Developers · 开发者 | Internals / Community | `architecture`, `data` / `CONTRIBUTING`, `README` |

Tushare guides live under `docs/{en,zh}/tushare/`. The last two developer pages use the repository root files and their `_ZH.md` translations. Other guides live directly under each language directory.

## Update a guide

1. Edit both translations. Keep the language links reciprocal, the examples in sync and the heading anchors stable. Link to the Markdown source with relative paths.
2. Register each new page once in [navigation.mjs](navigation.mjs) and update the table above. The build checks for duplicates, missing pages and broken links. The homepage reuses labeled example blocks from the guides.
3. For diagrams, edit [art.mjs](art.mjs) or [figures/](figures/), run `npm run figures --prefix website` from the repository root and commit the generated SVGs. Keep time zones and units in the surrounding text.

## Check and publish

Use Node.js 22 and run the following commands at the repository root.

```sh
npm ci --ignore-scripts --prefix website
npm run build --prefix website
npm test --prefix website
python -m http.server 4178 --bind 127.0.0.1 --directory website/dist
```

Check [English](http://127.0.0.1:4178/) and [Chinese](http://127.0.0.1:4178/zh/) at desktop and phone widths. Try the menu, a nested Tushare guide, language switching, search and figures in both themes. [Deploy / Documentation](../.github/workflows/deploy-docs.yml) builds and tests matching changes on `main` before publishing [GitHub Pages](https://flowllm-ai.github.io/finance-mcp/).
