import { records, explorer } from './sources.mjs'
import { createHash } from 'node:crypto'
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { dirname, join, normalize } from 'node:path/posix'
import { fileURLToPath } from 'node:url'
import MarkdownIt from 'markdown-it'
import Slugger from 'github-slugger'
import { parse as parseToml } from 'smol-toml'
import { codeBlock, repo } from './ui.mjs'
import { enhance } from './tushare.mjs'
import { renderPage } from './pages.mjs'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
const out = 'website/dist'
const read = file => readFileSync(file, 'utf8')
function write(file, source) {
  mkdirSync(dirname(join(out, file)), { recursive: true })
  writeFileSync(join(out, file), source)
}

// The brand can change between package releases. Refresh cached icons with the artwork.
function brandUrl(path) {
  const digest = createHash('sha256').update(read(path)).digest('hex').slice(0,12)
  return path.split('/').slice(1).join('/') + '?v=' + digest
}
const brand = { mark:brandUrl('website/assets/mark.svg'), logo:brandUrl('docs/figure/logo.svg') }

const { project } = parseToml(read('pyproject.toml'))
const author = project.authors.map(person => person.name).join(', ')
const keywords = project.keywords.join(', ')
const python = project['requires-python'].replace(/^>=(\d+(?:\.\d+)*)$/, '$1+')
rmSync(out, { recursive: true, force: true })
cpSync('docs/data/tushare.csv',out+'/data/tushare.csv')
cpSync('website/assets', out + '/assets', { recursive: true })
cpSync('docs/figure', out + '/figure', { recursive: true, filter: file => !file.includes('.') || file.endsWith('.svg') })
for (const name of ['finance-mcp-animated', 'finance-flow-compact']) {
  const flow = read('docs/figure/' + name + '.svg')
  write('figure/' + name + '-still.svg', flow.replace('@media(prefers-reduced-motion:no-preference)', '@media print'))
}
for (const font of ['geist', 'space-grotesk', 'jetbrains-mono']) {
  const variable = font !== 'jetbrains-mono'
  const dir = `website/node_modules/@fontsource${variable ? '-variable' : ''}/${font}`
  cpSync(`${dir}/files/${font}-latin-${variable ? 'wght' : '400'}-normal.woff2`, `${out}/assets/${font}.woff2`)
  cpSync(dir + '/LICENSE', `${out}/assets/${font}-LICENSE.txt`)
}

const sources = new Map()
const pages = []

for (const lang of ['en', 'zh']) {
  const t = (en, zh) => lang === 'en' ? en : zh
  const home = t('', 'zh/')
  const catalog = records(t)
  const folder = 'docs/' + lang + '/'
  const files = readdirSync(folder, { recursive: true }).filter(file => file.endsWith('.md')).sort()
  const tabs = [
    ['start', t('Docs', '文档'), ['index.md', 'quickstart.md', 'tools.md', 'api.md']],
    ['guides', t('Data catalog', '数据目录'), ['sources.md', 'field-notes.md', 'news.md', 'calendars.md', 'klines.md', 'commodities.md',
      ...['overview','pitfalls','catalog','schedule','stocks','etf','indices','hk','us-global','realtime','workspace','storage','limits']
        .map(name => 'tushare/' + name + '.md')]],
    ['reference', t('Downloads', '下载管理'), ['downloads.md', 'configuration.md', 'workspace.md', 'maintenance.md']],
    ['skills', 'Agent Skill', ['agents.md']],
    ['developers', t('Developers', '开发与贡献'), ['architecture.md', 'data.md', 'contributing.md', 'readme']],
  ]

  function add(key, url, file, tab, group) {
    const page = { lang, t, catalog, key, url, file, tab, group, author, keywords, python, brand, root: '../'.repeat(url.split('/').length - 1) }
    if (file) {
      if (sources.has(file)) throw Error('Duplicate tab entry for ' + file)
      const content = read(file)
      if (key === 'readme') {
        page.title = 'README'
        // Use the site navigation in place of the repository links. Keep the original introduction.
        page.tagline = content.match(/<strong>([^<]+)<\/strong>/)?.[1].trim()
        if (!page.tagline) throw Error('Missing tagline in ' + file)
        page.body = page.tagline + '\n\n' +
          content.slice(content.indexOf('## ')).replace(/<img src="([^"]+)"[^>]+alt="([^"]+)">/g, '![$2]($1)')
      } else {
        const [header, body] = content.split(/\n\s*\[(?:中文|简体中文|English)\]\([^)]+\)\s*\n/)
        if (!body || !/^# .+$/.test(header)) throw Error('Check title and language link in ' + file)
        page.title = header.slice(2)
        page.body = body
      }
      sources.set(file, page)
    } else {
      page.title = t('Home', '首页')
    }
    pages.push(page)
  }
  add('home', home, null, 'home', t('Home', '首页'))
  for (const [tab, group, entries] of tabs) {
    for (const key of entries) {
      if (key === 'readme' || key === 'contributing.md') {
        const stem = key === 'readme' ? 'README' : 'CONTRIBUTING'
        add(key, home + stem.toLowerCase() + '/', stem + t('.md', '_ZH.md'), tab, group)
        continue
      }
      const url = key === 'index.md' ? folder : folder + key.slice(0, -3) + '/'
      add(key, url, folder + key, tab, group)
    }
  }
  for (const key of files) if (!sources.has(folder + key)) throw Error('Missing navigation for ' + key)
}

// Keep public README links inside the current build, including in local previews.
const published = new Map(pages.map(page => [project.urls.Homepage + page.url, page]))
function destination(page, url) {
  const path = url.split(/[?#]/, 1)[0]
  const suffix = url.slice(path.length)
  const anchor = suffix.split('#')[1]
  function pageLink(target) {
    // Landing page IDs come from the HTML template and are checked in the rendered site tests.
    if (anchor && target.file) page.anchors.push({ target, anchor })
    return page.root + (target.url || './') + suffix
  }
  if (path.startsWith(project.urls.Homepage)) {
    const target = published.get(path)
    if (!target) throw Error(`${page.file} links to missing ${path}`)
    return pageLink(target)
  }
  const local = path.replace(/^https:\/\/(?:github\.com\/flowllm-ai\/finance-mcp\/(?:blob|tree)|raw\.githubusercontent\.com\/flowllm-ai\/finance-mcp)\/main\//i, '')
  if (/^(?:\w+:|\/\/)/.test(local)) return url
  const file = path ? normalize(local === path ? join(dirname(page.file), local) : local) : page.file
  const target = sources.get(file)
  if (target) return pageLink(target)
  if (!existsSync(file) || file.startsWith('..')) throw Error(`${page.file} links to missing ${file}`)
  if (file.startsWith('docs/figure/') || file.startsWith('docs/data/')) return page.root + file.slice(5) + suffix
  return `${repo}/${statSync(file).isDirectory() ? 'tree' : 'blob'}/main/${file}${suffix}`
}

const md = new MarkdownIt({ html: true }).disable('html_inline')
// Keep the collapsible API examples without accepting arbitrary HTML in guides.
md.renderer.rules.html_block = (tokens, i) => {
  const html = tokens[i].content
  if (/<(?!\/?(?:details|summary|code)>)/.test(html)) throw Error('Unexpected HTML in documentation')
  return html
}
md.renderer.rules.fence = (tokens, i, options, env) => codeBlock(tokens[i].content, tokens[i].info, env.t)
md.renderer.rules.table_open = () => '<div class="table-wrap"><table>'
md.renderer.rules.table_close = () => '</table></div>'

// A case starts with a numbered heading and one line of API names.
// The same Markdown drives search, the guide and the links on each dataset.
function indexCase(page, heading, paragraph) {
  const code = heading.title.match(/^T\d+\b/)?.[0]
  const apis = paragraph?.children?.filter(c => c.type === 'code_inline').map(c => c.content)
  if (!code || !apis?.length || new Set(apis).size !== apis.length || page.cases.has(code)) {
    throw Error('Check case ' + heading.title)
  }
  page.cases.set(code, apis)
  for (const id of apis) {
    const row = page.catalog.find(r => r.id === id && r.group === 'tushare')
    if (!row) throw Error('Check API ' + id + ' in ' + code)
    row.cases ??= []
    row.cases.push({ title: heading.title, url: 'tushare/pitfalls/#' + heading.id })
  }
}

function parse(page) {
  const slugger = new Slugger()
  const tokens = md.parse(page.body, page)
  page.toc = []
  page.anchors = []
  page.examples = {}
  if (page.key === 'tushare/pitfalls.md') page.cases = new Map()
  page.search = [{ title: page.title, section: '', url: page.url, text: '' }]
  for (const [i, token] of tokens.entries()) {
    if (token.type === 'html_block') {
      const label = token.content.trim().match(/^<!-- example ([a-z]+) -->$/)?.[1]
      if (label) {
        const block = tokens[i + 1]
        if (block?.type !== 'fence' || label in page.examples) throw Error(`Invalid example ${label} in ${page.file}`)
        page.examples[label] = block.content.trimEnd()
        token.content = ''
      }
    }
    if (token.type === 'heading_open') {
      const title = tokens[i + 1].children.map(item => item.content).join('')
      const id = slugger.slug(title)
      token.attrSet('id', id)
      page.toc.push({ title, id, tag: token.tag })
      if (page.cases && token.tag === 'h3') {
        // heading_open, inline, heading_close, paragraph_open, inline
        const labels = tokens[i + 3]?.type === 'paragraph_open' && tokens[i + 4]
        indexCase(page, page.toc.at(-1), labels)
      }
      page.search.push({ title: page.title, section: title, url: page.url + '#' + id, text: '' })
    }
    for (const child of token.children ?? []) {
      const attr = child.type === 'image' ? 'src' : 'href'
      const url = child.attrGet(attr)
      if (url) child.attrSet(attr, destination(page, url))
    }
    if (token.type === 'inline' && tokens[i - 1]?.type !== 'heading_open') {
      page.search.at(-1).text += token.children.map(child => child.content).join('') + ' '
    }
    if (token.type === 'fence') page.search.at(-1).text += token.content + ' '
  }
  page.article = md.renderer.render(tokens, md.options, page)
  enhance(page)
}
for (const page of sources.values()) parse(page)

const guides = pages.filter(p => p.cases)
if (guides.length !== 2) throw Error('Missing Tushare field notes')
for (const page of guides) {
  const other = guides.find(p => p.lang !== page.lang)
  if (JSON.stringify([...page.cases]) !== JSON.stringify([...other.cases])) throw Error('Check translated cases')
  for (const row of page.catalog.filter(row => row.cases)) {
    const alternate = other.catalog.find(r => r.id === row.id)
    row.tags += ' ' + [...row.cases, ...alternate.cases].map(c => c.title).join(' ')
  }
  write('data/' + page.lang + '.json', JSON.stringify(page.catalog))
}
for (const page of pages) {
  if (page.key === 'sources.md') page.article += explorer(page)
  const peers = pages.filter(p => p.lang === page.lang)
  const other = pages.find(p => p.lang !== page.lang && p.key === page.key)
  if (!other || other.tab !== page.tab) throw Error('Missing translation for ' + page.file)
  for (const { target, anchor } of page.anchors ?? []) {
    if (!target.toc.some(h => h.id === decodeURIComponent(anchor))) throw Error(`Missing ${target.file}#${anchor}`)
  }
  if (!page.file) write('search/' + page.lang + '/index.json', JSON.stringify(peers.flatMap(p => p.search ?? [])))
  write(page.url + 'index.html', renderPage(page, peers, other))
}
console.log(`Built ${pages.length} pages in ${out}`)
