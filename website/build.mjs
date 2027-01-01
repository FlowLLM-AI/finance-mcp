import { createHash } from 'node:crypto'
import { buildSite } from '@flowllm-ai/docs'
import { navigation, implementation } from './navigation.mjs'
import { landing } from './landing.mjs'
import { records, explorer, guideLinks } from './sources.mjs'
import { enhance } from './tushare.mjs'
import { publishCases } from './pitfalls.mjs'

function finalize(pages, write) {
  publishCases(pages, write)
  for (const page of pages) {
    if (!page.file) continue
    enhance(page)
    page.article = guideLinks(page)
    if (page.key === 'sources.md') page.article += explorer(page)
  }
}

buildSite(new URL('../', import.meta.url), {
  name: 'Finance MCP',
  repo: 'https://github.com/FlowLLM-AI/finance-mcp',
  themeKey: 'finance-mcp-theme',
  search: 'search.mjs',
  landing, finalize,
  footer: t => [['index.md', t('Docs', '文档')], ['tools.md', t('Tools', '工具')], ['readme', 'README'], ['contributing.md', t('Contributing', '参与贡献')]],
  prepare({ read, write, copy }) {
    // The brand can change between package releases. Refresh cached icons with the artwork.
    function brandUrl(path) {
      const digest = createHash('sha256').update(read(path)).digest('hex').slice(0, 12)
      return path.split('/').slice(1).join('/') + '?v=' + digest
    }
    const brand = { mark: brandUrl('website/assets/mark.svg'), logo: brandUrl('docs/figure/logo.svg') }
    copy('docs/data/tushare.csv', 'data/tushare.csv')
    copy('docs/figure', 'figure')
    for (const name of ['finance-mcp-animated', 'finance-flow-compact']) {
      const flow = read('docs/figure/' + name + '.svg')
      write('figure/' + name + '-still.svg', flow.replace('@media(prefers-reduced-motion:no-preference)', '@media print'))
    }
    return brand
  },
  data: t => ({ catalog: records(t) }),
  assets({ key, file }) {
    if (!file || key === 'sources.md') return ['catalog.css', 'catalog.mjs']
    const extras = ['guides.css']
    if (['tushare/catalog.md', 'tushare/schedule.md'].includes(key)) extras.push('tushare.css', 'tushare.mjs')
    return extras
  },
  navigation(t) {
    const tabs = navigation(t).map(([id, title, groups]) => ({
      id, title, groups: groups.map(([title, keys]) => ({ title, keys })),
    }))
    return { tabs, labels: { 'index.md': t('Documentation overview', '文档导览') } }
  },
  route({ key, folder, prefix, t }) {
    if (key === 'readme' || key === 'contributing.md') {
      const stem = key === 'readme' ? 'README' : 'CONTRIBUTING'
      return { file: stem + t('.md', '_ZH.md'), url: prefix + stem.toLowerCase() + '/' }
    }
    return { file: folder + key, url: key === 'index.md' ? folder : folder + key.slice(0, -3) + '/' }
  },
  implementation({ key }) {
    if (!implementation[key]) throw Error('Missing implementation for ' + key)
    return implementation[key]
  },
})
