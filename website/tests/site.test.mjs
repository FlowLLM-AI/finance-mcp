import { navigation, implementation } from '../navigation.mjs'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import test from 'node:test'
import { parse } from 'parse5'
import { parse as parseToml } from 'smol-toml'

const site = new URL('https://flowllm-ai.github.io/finance-mcp/')
const dist = new URL('../dist/', import.meta.url)
const read = path => readFileSync(new URL(path, dist), 'utf8')
const files = new Set(readdirSync(dist, { recursive: true }).map(file => file.replaceAll('\\', '/')))
const pages = new Map()
const readmeFigures = ['logo.svg', 'readme-catalog.svg', 'readme-repair.svg', 'readme-skill.svg']

function textContent(node) {
  return node.value ?? node.childNodes.map(textContent).join('')
}

// Track links as the browser resolves them, including the project path on GitHub Pages.
function inspect(path) {
  const page = { path, refs: [], blocks: [], sections: [], ids: new Set(), sidebar: new Set(), pager: new Set(), tabs: new Set() }
  page.activeTabs = []
  page.groups = []
  page.sectionLinks = []
  page.shortcuts = new Set()
  const base = new URL(path, site)
  function visit(node, nav) {
    const attrs = Object.fromEntries((node.attrs ?? []).map(({ name, value }) => [name, value]))
    if (node.tagName === 'html') {
      page.lang = attrs.lang.slice(0, 2)
      page.tab = attrs['data-tab']
      assert.equal(attrs['data-theme'], 'light', path)
    }
    if (node.tagName === 'svg') assert.equal(attrs.fill, 'none', `Inline SVG in ${path}`)
    if (node.tagName === 'nav') nav = attrs.class
    if (nav === 'sidebar' && node.tagName === 'summary') {
      assert.equal(node.parentNode.tagName, 'details', path)
      page.groups.push(textContent(node))
    }
    if (node.tagName === 'meta' && attrs.name === 'description') page.description = attrs.content
    if (node.tagName === 'meta' && attrs.name === 'keywords') page.keywords = attrs.content
    if (node.tagName === 'h2') page.sections.push(page.blocks.length)
    if (node.tagName === 'code' && attrs['data-language']) page.blocks.push(textContent(node))
    if (node.tagName === 'img' && attrs.src.includes('figure/')) {
      assert.ok(attrs.alt?.trim(), `Missing alternative text for ${attrs.src} on ${path}`)
    }
    if (attrs.id) {
      assert.ok(!page.ids.has(attrs.id), `Duplicate id ${attrs.id} in ${path}`)
      page.ids.add(attrs.id)
    }
    const ref = attrs.href ?? attrs.src
    if (ref !== undefined) {
      const url = new URL(ref, base)
      if (url.origin === site.origin) {
        assert.ok(!ref.startsWith(site.origin), `${path} leaves the local preview at ${ref}`)
        assert.ok(url.pathname.startsWith(site.pathname), `${path} points outside the project at ${ref}`)
        const to = decodeURIComponent(url.pathname.slice(site.pathname.length))
        page.refs.push([to, decodeURIComponent(url.hash.slice(1))])
        if (attrs.rel === 'alternate') page.translation = to
        if (node.tagName === 'a' && to === page.translation && path !== 'docs/en/tushare/pitfalls/') {
          assert.equal(attrs.class, 'locale', path)
        }
        // A single reference or an inline link can explain the current example.
        const parent = node.parentNode
        if (node.tagName === 'a' && !url.hash && parent.tagName === 'p' && parent.parentNode.tagName === 'article') {
          const row = parent.childNodes
          if (row.length > 1 && row.every(child => child.tagName === 'a' || /^\s*·\s*$/.test(child.value))) {
            page.shortcuts.add(to)
          }
        }
        if (node.tagName === 'a' && attrs.class === 'locale') {
          assert.ok(attrs['aria-label'], path)
          page.switchTo = [to, attrs.hreflang]
        }
        if (node.tagName === 'a' && nav) page[nav].add(to)
        if (nav === 'sidebar' && node.tagName === 'a') page.sectionLinks.push(to)
        if (nav === 'tabs' && attrs['aria-current']) page.activeTabs.push(to)
      }
    }
    for (const child of node.childNodes ?? []) visit(child, nav)
  }
  visit(parse(read(path + 'index.html')))
  return page
}

for (const file of files) {
  if (file.endsWith('index.html')) {
    const path = file.slice(0, -'index.html'.length)
    pages.set(path, inspect(path))
  }
}

function checkTarget(path, hash, source) {
  const page = pages.get(path)
  assert.ok(page || (path && !path.endsWith('/') && files.has(path)), `${source} links to missing ${path}`)
  if (hash) assert.ok(page?.ids.has(hash), `${source} links to missing ${path}#${hash}`)
}

test('both homepages, READMEs and documentation indexes ship with working links and assets', () => {
  for (const path of ['', 'zh/', 'readme/', 'zh/readme/', 'docs/en/', 'docs/zh/']) assert.ok(pages.has(path), path)
  for (const page of pages.values()) {
    for (const [path, hash] of page.refs) checkTarget(path, hash, page.path)
  }
  for (const file of files) {
    if (!file.endsWith('.css')) continue
    for (const [, ref] of read(file).matchAll(/url\(['"]?([^'")]+)['"]?\)/g)) {
      const url = new URL(ref, new URL(file, site))
      assert.ok(files.has(url.pathname.slice(site.pathname.length)), `${file} links to missing ${ref}`)
    }
  }
})

test('site keywords and the English tagline match the Python package', () => {
  const { project } = parseToml(readFileSync(new URL('../../pyproject.toml', import.meta.url), 'utf8'))
  for (const page of pages.values()) assert.equal(page.keywords, project.keywords.join(', '), page.path)
  assert.equal(pages.get('').description, project.description)
  for (const [lang, home] of [['en', ''], ['zh', 'zh/']]) {
    const tagline = pages.get(home).description
    const html = read(home + 'index.html')
    assert.ok(html.includes(`<p class="tagline">${tagline}</p>`))
    assert.ok(html.includes(`<title>Finance MCP — ${tagline.replace(/[.。]$/, '')}</title>`))
    assert.equal(pages.get(home + 'readme/').description, tagline)
    assert.ok(pages.get(`docs/${lang}/`).description.startsWith(tagline))
  }
})

test('the PyPI README uses public diagrams and the Chinese README previews local diagrams', () => {
  for (const [file, lang, home] of [['README.md', 'en', ''], ['README_ZH.md', 'zh', 'zh/']]) {
    const markdown = readFileSync(new URL('../../' + file, import.meta.url), 'utf8')
    const license = lang === 'en' ? 'License' : '许可证'
    assert.ok(markdown.includes(`## ⚖️ ${license}\n\n`), file)
    assert.doesNotMatch(markdown, /img\.shields\.io\/pypi\/v\//)
    const figures = lang === 'en'
      ? 'https://raw.githubusercontent.com/flowllm-ai/finance-mcp/main/docs/figure/'
      : 'docs/figure/'
    for (const name of readmeFigures) {
      assert.ok(markdown.includes(`src="${figures}${name}"`), `${file} is missing ${name}`)
      assert.ok(files.has('figure/' + name), name)
    }
    const targets = new Set()
    for (const [, href] of markdown.matchAll(/(?:(?:href|src)="|\]\()([^")\s]+)/g)) {
      if (href.startsWith(figures) && readmeFigures.includes(href.slice(figures.length))) continue
      assert.match(href, /^https:\/\//, `${file} needs an absolute URL for ${href}`)
      if (!href.startsWith(site.href)) continue
      const url = new URL(href)
      const path = url.pathname.slice(site.pathname.length)
      checkTarget(path, decodeURIComponent(url.hash.slice(1)), file)
      targets.add(path)
    }
    const readme = pages.get(home + 'readme/')
    assert.ok(readme.refs.some(([path, id]) => path === home && id === 'examples'), file)
    for (const path of [home, 'readme/', 'zh/readme/', home + 'contributing/', `docs/${lang}/`, `docs/${lang}/agents/`]) {
      assert.ok(targets.has(path), `${file} is missing a link to ${site.href}${path}`)
    }
  }
})

test('the landing page, README and guide use the same local service examples', () => {
  const news = JSON.parse(readFileSync(new URL('../../finance_mcp/plugins/finance/resources/news/catalog.json', import.meta.url), 'utf8'))
  for (const [lang, home] of [['en', ''], ['zh', 'zh/']]) {
    const guide = `docs/${lang}/quickstart/`
    const { blocks, sections } = pages.get(guide)
    const readme = pages.get(home + 'readme/')
    const landing = pages.get(home).blocks
    const git = 'git clone https://github.com/FlowLLM-AI/finance-mcp.git\ncd finance-mcp\npip install .'
    const steps = ['pip install finance-mcp', git, 'finance-mcp start', 'finance-mcp news_catalog --json']
    const entries = sections.map(i => blocks[i])
    assert.match(entries.pop(), /^export FINANCE_MCP_TOKEN=.*\ndocker compose up --build --wait\ndocker compose exec finance-mcp finance-mcp news_catalog$/)
    assert.deepEqual(entries, [steps[0], ...steps.slice(2)])
    assert.deepEqual(readme.blocks.slice(0, steps.length), steps)
    assert.ok(pages.get(home + 'contributing/').blocks.includes("pip install -e '.[dev]'\npip check"))
    const sample = JSON.parse(readme.blocks[steps.length])
    const { interval_minutes, history } = news.cls
    assert.deepEqual(sample.answer.cls, { interval_minutes, history, type: 'news', last_success: null })
    const setup = landing.indexOf(steps[0])
    assert.ok(setup >= 0)
    assert.deepEqual(landing.slice(setup, setup + steps.length), steps)
    assert.ok(readme.refs.some(([to, id]) => to === guide && id === 'docker'))
    assert.deepEqual(JSON.parse(blocks.find(code => code.startsWith('{'))), {
      success: true, answer: { items: [] }, metadata: { job: 'news_read' },
    })
    const api = pages.get(`docs/${lang}/api/`).blocks
    assert.deepEqual(api.slice(0, 2), [steps[2], 'finance-mcp news_read source=cls limit=5'])
    for (const code of api.slice(1, 5)) assert.ok(landing.includes(code))
    assert.ok(pages.get(`docs/${lang}/agents/`).blocks.some(code => code.includes('finance-mcp help name=news_read_changes')))
    const html = read(home + 'index.html')
    for (const name of ['cls','nbs_calendar','binance_daily','wti_daily','daily','rt_etf_k']) assert.ok(html.includes(`id="${name}"`))
    for (const method of ['cli', 'mcp', 'http', 'sdk']) assert.ok(html.includes(`data-panel="${method}"`))
    assert.ok(!html.includes('flowdemo'))
  }
})

test('the client reference covers the same read from both getting-started pages', () => {
  for (const [lang, home] of [['en', ''], ['zh', 'zh/']]) {
    const api = 'docs/' + lang + '/api/'
    const [, cli, mcp, http, sdk] = pages.get(api).blocks
    for (const path of [home + 'readme/', 'docs/' + lang + '/quickstart/']) {
      const guide = pages.get(path)
      assert.ok(guide.refs.some(([to]) => to === api), path)
      assert.ok(guide.blocks.includes(cli), path)
    }
    assert.match(read(home + 'readme/index.html'), /TUSHARE_TOKEN[\s\S]*FINANCE_MCP_TOKEN/)
    assert.match(http, /curl --json .*"limit":5.*FINANCE_MCP_URL.*jobs\/news_read/)
    assert.match(mcp, /FINANCE_MCP_URL[\s\S]*FINANCE_MCP_TOKEN[\s\S]*client.call_tool\("news_read".*"limit": 5/)
    assert.ok(sdk.includes('async with FinanceMcpApp()') && sdk.includes('app.call("news_read", source="cls", limit=5)'))
  }
})

test('both languages show the same examples and link back to the same tab', () => {
  const examples = page => page.blocks.map(code =>
    code.replace(/^# (?!export |HTTP |MCP |curl ).*$/gm, '#'))
  for (const page of pages.values()) {
    const other = pages.get(page.translation)
    assert.ok(other, page.path)
    assert.deepEqual(page.switchTo, [other.path, other.lang], page.path)
    assert.notEqual(page.lang, other.lang, page.path)
    assert.equal(other.translation, page.path)
    assert.equal(other.tab, page.tab, page.path)
    if ([page.path, other.path].includes('docs/en/tushare/pitfalls/')) {
      assert.deepEqual(pages.get('docs/en/tushare/pitfalls/').blocks, [])
    } else {
      assert.deepEqual(examples(other), examples(page), page.path)
    }
  }
})

test('each page uses the same versioned mark for navigation, footer and favicon', () => {
  const marks = new Set()
  for (const path of pages.keys()) {
    const html = read(path + 'index.html')
    const refs = html.match(/assets\/mark\.svg\?v=[a-f0-9]{12}/g) ?? []
    assert.equal(refs.length,3,path)
    for (const ref of refs) marks.add(ref)
    if (path.endsWith('readme/')) assert.match(html,/figure\/logo\.svg\?v=[a-f0-9]{12}/)
  }
  assert.equal(marks.size,1)
})

test('standalone images and reduced-motion copies keep a transparent canvas', () => {
  for (const path of files) {
    if (!path.endsWith('.svg')) continue
    const svg = read(path)
    const [, width, height] = svg.match(/viewBox="0 0 (\d+) (\d+)"/)
    assert.doesNotMatch(svg, /background(?:-color)?\s*:/i, path)
    // A rounded backdrop still hides the host page, even with clear corners.
    for (const [rect] of svg.matchAll(/<rect\b[^>]*>/g)) {
      const attrs = Object.fromEntries([...rect.matchAll(/(\w+)="([^"]*)"/g)].map(([,k,v])=>[k,v]))
      const covers = (value, total) => value === '100%' || Number(value) >= Number(total)
      assert.ok(!covers(attrs.width, width) || !covers(attrs.height, height), path + ' has a canvas-sized rectangle')
    }
  }
})

test('all illustrations are reproducible, transparent and English-only', async () => {
  const { figures } = await import('../art.mjs')
  const generated = figures(JSON.parse(read('data/en.json')))
  const assets = [...files].filter(path => /^(figure|assets)\/.*\.svg$/.test(path) && !path.endsWith('-still.svg'))
  // The restored wordmark is the source for the blue tile in the generated illustrations.
  const logo = readFileSync(new URL('../../docs/figure/logo.svg',import.meta.url),'utf8')
  assert.equal(read('figure/logo.svg'),logo)
  assert.deepEqual(new Set(assets),new Set(['figure/logo.svg',...Object.keys(generated)]))
  const branded = new Set(['assets/mark.svg','figure/readme-catalog.svg','figure/finance-mcp-animated.svg','figure/finance-flow-compact.svg'])
  for (const [path,svg] of Object.entries(generated)) {
    assert.match(svg, /^<svg [^>]*fill="none"/, path)
    assert.equal(read(path),svg,`Run npm run figures --prefix website to update ${path}`)
    assert.doesNotMatch(svg, /\p{Script=Han}|<image|<filter/u,path)
    if (path!=='assets/mark.svg') assert.match(svg, /prefers-color-scheme:dark/,path)
    if (branded.has(path)) {
      assert.ok(svg.includes(logo.match(/<g id="mark">[^]*?<\/g>/)[0]),path)
      assert.ok(svg.includes(logo.match(/<linearGradient id="tile"[^]*?<\/linearGradient>/)[0]),path)
    } else {
      assert.doesNotMatch(svg, /Gradient|<rect[^>]*fill=/,path)
    }
  }
  for (const name of ['README.md','README_ZH.md']) {
    const source = readFileSync(new URL('../../'+name,import.meta.url),'utf8')
    const width = Number(source.match(/alt="Finance MCP" width="(\d+)"/)?.[1])
    const [,w,h] = logo.match(/viewBox="0 0 (\d+) (\d+)"/)
    assert.ok(Math.abs(width*h/w - 440*128/624) < 0.5, name+' logo height')
    const badges = []
    for (const [,src] of source.matchAll(/<img src="([^"]+)"/g)) {
      if (src.startsWith('https://img.shields.io/')) badges.push(src)
      else assert.ok(readmeFigures.includes(src.split('/').at(-1)),src)
    }
    assert.equal(badges.length,11)
    assert.ok(badges.every(src=>!/\p{Script=Han}/u.test(decodeURIComponent(src))))
    assert.doesNotMatch(source.split('## ')[0], /<a [^>]*>[^<]+<\/a>/)
  }
})

test('the README and both dataset guides render their diagrams in each language', () => {
  for (const [lang, home] of [['en', ''], ['zh', 'zh/']]) {
    for (const [path, name] of [
      ...readmeFigures.map(name => [home+'readme/', name]),
      [`docs/${lang}/news/`, 'news-cursor.svg'],
      [`docs/${lang}/klines/`, 'utc-day.svg'],
      [`docs/${lang}/klines/`, 'minute-window.svg'],
      [`docs/${lang}/replay/`, 'news-history.svg'],
    ]) {
      assert.ok(pages.get(path).refs.some(([ref]) => ref === 'figure/' + name), `${path} needs ${name}`)
    }
  }
  assert.match(read('figure/finance-mcp-animated.svg'), /prefers-reduced-motion/)
})

test('HTTP download examples post to the authenticated job route', () => {
  for (const lang of ['en', 'zh']) {
    const { blocks } = pages.get(`docs/${lang}/api/`)
    const commands = blocks.filter(code => code.startsWith('curl') && code.includes('market_download'))
    assert.equal(commands.length, 1)
    assert.match(commands[0], /Authorization: Bearer \$FINANCE_MCP_TOKEN/)
    assert.match(commands[0], /\/jobs\/market_download"$/)
  }
})

test('navigation stays within tabs and search spans the entire language', () => {
  const all = [...pages.values()]
  for (const page of all) {
    const peers = all.filter(p => p.lang === page.lang)
    const home = page.tab === 'home'
    const targets = peers.filter(p => home ? p.tab !== 'home' : p.tab === page.tab)
    const paths = new Set(targets.map(p => p.path))
    const tabs = new Set(['start', 'guides', 'tushare', 'downloads', 'reference', 'developers'])
    const entries = ['', 'sources/', 'tushare/overview/', 'configuration/', 'api/', 'lifecycle/']
      .map(slug => 'docs/' + page.lang + '/' + slug)
    assert.deepEqual([...page.tabs], entries, page.path)
    assert.deepEqual(page.activeTabs, entries.filter(path => pages.get(path).tab === page.tab), page.path)
    assert.equal(page.tabs.size, tabs.size, page.path)
    assert.deepEqual(new Set([...page.tabs].map(to => pages.get(to).tab)), tabs, page.path)
    if (!home) {
      // Both the drawer and the desktop sidebar must match the localized navigation.
      const menu = navigation((en, zh) => page.lang === 'en' ? en : zh)
      const groups = menu.find(([tab]) => tab === page.tab)[2].map(([title]) => title)
      assert.deepEqual(page.groups, [...groups, ...groups], page.path)
      assert.deepEqual(page.sidebar, paths, page.path)
      const ordered = [...page.sidebar]
      assert.deepEqual(page.sectionLinks, [...ordered, ...ordered], page.path)
      const i = ordered.indexOf(page.path)
      assert.deepEqual([...page.pager], [ordered[i - 1], ordered[i + 1]].filter(Boolean), page.path)
      for (const path of page.pager) assert.ok(paths.has(path), `${page.path} links to another tab via pager`)
      for (const target of [entries[0], ...page.pager]) {
        assert.ok(!page.shortcuts.has(target), `Duplicate navigation from ${page.path} to ${target}`)
      }
    }
    if (!home) continue
    const file = `search/${page.lang}.json`
    const results = JSON.parse(read(file)).map(entry => entry.url.split('#'))
    for (const [path, hash] of results) checkTarget(path, hash, file)
    assert.deepEqual(new Set(results.map(([path]) => path)), paths, file)
  }
})

test('Tushare timeline and list have matching times and expandable API links', async () => {
  const {schedule, track, timeLabel} = await import('../assets/timeline.mjs')
  for (const lang of ['en','zh']) {
    const html = read(`docs/${lang}/tushare/schedule/index.html`)
    assert.match(html, /assets\/tushare\.css/)
    assert.match(read(`docs/${lang}/tushare/catalog/index.html`), /assets\/tushare\.css/)
    assert.match(html, /data-view="timeline"/)
    assert.match(html, /data-view="list"/)
    const rows = [...html.matchAll(/<details class="ts-entry"[^>]*>([\s\S]*?)<\/details>/g)]
    assert.equal(rows.length,21)
    assert.equal([...html.matchAll(/href="\.\.\/catalog\/#api-/g)].length,53)
    assert.doesNotMatch(html, /#api-rt(?:_etf)?_k"/)
    for (const [i,[zh,en,points]] of schedule().entries()) {
      const row = rows[i][1]
      const times = timeLabel(points, lang === 'zh')
      assert.ok(row.includes(lang === 'zh' ? zh : en))
      assert.ok(row.includes(`<span class="ts-times">${times}</span>`))
      assert.deepEqual([...row.matchAll(/data-time="([^"]+)"/g)].map(m=>m[1]),times.split(' · '))
    }
  }
  const live = schedule().find(([name])=>name === '股票实时行情')[2]
  assert.equal(timeLabel(live,false),'09:30–11:30 · 13:01–15:00 · 15:05')
  assert.equal(track([]),'')
  assert.equal(timeLabel([],true),'休市')
})

test('Tushare ships all catalog entries, schedules, static diagrams and data', async () => {
  const { schedule } = await import('../assets/timeline.mjs')
  const { chart } = await import('../figures/tushare.mjs')
  const { parse: csv } = await import('csv-parse/sync')
  const [headers, ...records] = csv(read('data/tushare.csv'))
  assert.equal(headers.length, 18)
  assert.equal(records.length, 286)
  assert.equal(new Set(records.map(row => row[1])).size, records.length)
  for (const lang of ['zh','en']) {
    const catalog = pages.get(`docs/${lang}/tushare/catalog/`)
    for (const row of records) assert.ok(catalog.ids.has('api-' + row[1]), row[1])
    assert.equal(read(`figure/tushare-${lang}.svg`), chart())
  }
  for (const open of [true, false]) {
    for (const winter of [true, false]) {
      const groups = new Map(schedule(open, winter).map(([name, , times]) => [name,times]))
      assert.equal(groups.size,21)
      assert.deepEqual(groups.get('ETF 份额'),open ? [555,960,1020,1080,1140,1200,1260,1320] : [])
      assert.equal(groups.get('ETF 盘后日表').includes(555),false)
      assert.deepEqual(groups.get('融资融券明细'),open ? [515,545,960,1020,1080,1140,1200,1260,1320] : [])
      assert.equal(groups.get('美股整表').length,4)
      assert.equal(groups.get('全球指数').length,open ? 9 : 12)
      assert.equal(groups.get('美股日表').includes(910),open)
      assert.equal(groups.get('股票实时行情').length,open ? 242 : 0)
    }
  }
})

test('catalog search, filters, bookmarks and guide links agree with the static pages', async () => {
  const { matches } = await import('../assets/records.mjs')
  for (const lang of ['zh','en']) {
    const rows = JSON.parse(read('data/'+lang+'.json'))
    const page = pages.get('docs/'+lang+'/sources/')
    assert.equal(new Set(rows.map(r=>r.id)).size,300)
    for (const row of rows) {
      assert.ok(page.ids.has(row.id))
      const [guide,id] = row.guide.split('#')
      checkTarget('docs/'+lang+'/'+guide,id,row.id)
      assert.ok(row.command.startsWith('finance-mcp '), row.id)
      assert.ok(!row.note.includes('undefined'), row.id)
    }
    assert.equal(matches(rows,{q:'daily'})[0].id,'daily')
    for (const q of ['btc','BTCUSDT','比特币','XAU','金价']) assert.equal(matches(rows,{q,group:'market'}).length,2,q)
    for (const [group,count] of Object.entries({news:7,calendar:2,market:5,tushare:286})) {
      assert.equal(matches(rows,{group}).length,count)
    }
    for (const [type,count] of Object.entries({live:13,dedicated:55,general:231})) {
      assert.equal(matches(rows,{group:'tushare',type}).length,count)
    }
    assert.equal(matches(rows,{group:'tushare',market:'a_etf',type:'dedicated'}).length,11)
    assert.equal(matches(rows,{group:'news',type:'backfill'})[0].id,'cls')
    assert.deepEqual(matches(rows,{q:'no-such-id'}),[])
  }
})

test('changing language preserves matching records and their order', async () => {
  const { matches } = await import('../assets/records.mjs')
  const catalogs = ['zh','en'].map(lang => JSON.parse(read('data/'+lang+'.json')))
  for (const q of ['历史','live','按账号权限','rolling','专用','日线','A 股 daily']) {
    const [zh,en] = catalogs.map(rows=>matches(rows,{q}).map(row=>row.id))
    assert.ok(zh.length>0,q)
    assert.deepEqual(zh,en,q)
  }
})

test('scheduled jobs expose clock times and data links', async () => {
  const { timetable } = await import('../sources.mjs')
  const jobs = timetable(en=>en)
  assert.equal(jobs.length,6)
  assert.deepEqual(jobs.find(j=>j.id==='market_daily_cron').times,['00:05','08:05','20:05'])
  assert.equal(new Set(jobs.flatMap(j=>j.targets)).size,14)
  for (const home of ['', 'zh/']) {
    for (const {id} of jobs) {
      assert.ok(pages.get(home).blocks.includes(`finance-mcp start schedules.${id}.enabled=false`))
    }
  }
})

test('the homepage connects the replay and first query to data, downloads and the Skill', async () => {
  const { illustration, cards } = await import('../art.mjs')
  for (const [name,compact] of [['finance-mcp-animated',false],['finance-flow-compact',true]]) {
    const source = read('figure/'+name+'.svg')
    assert.equal(source,illustration(compact))
    assert.doesNotMatch(source, /[\u4e00-\u9fff]|Python SDK|HTTP/)
    assert.doesNotMatch(read('figure/'+name+'-still.svg'),/prefers-reduced-motion:no-preference/)
  }
  for (const [lang,home] of [['en',''],['zh','zh/']]) {
    const html = read(home+'index.html')
    const order = ['replay','start','examples','data','downloads','schedule','skill'].map(id=>html.indexOf('id="'+id+'"'))
    assert.ok(order[0] > 0 && order.every((offset,i)=>!i || offset>order[i-1]))
    assert.match(html,/<details id="examples">/)
    for (const {group,id} of cards(false)) assert.ok(html.includes('sources/?group='+group+'#'+id))
    for (const key of ['downloads','field-notes']) {
      const path = 'docs/'+lang+'/'+key+'/'
      assert.ok(pages.get('docs/'+lang+'/').refs.some(([url])=>url===path))
      assert.ok(pages.get(home+'readme/').refs.some(([url])=>url===path))
    }
    for (const key of ['agents','field-notes','news','klines','tushare/stocks']) {
      const target = 'docs/'+lang+'/'+key+'/'
      assert.ok(pages.get(home).refs.some(([url])=>url===target),target)
      if (key!=='field-notes') {
        const notes = pages.get('docs/'+lang+'/field-notes/')
        assert.ok(notes.refs.some(([url])=>url===target),target)
      }
    }
  }
})

test('installation links list the matching Skill first and use a single installation name', () => {
  for (const [lang, home] of [['en', ''], ['zh', 'zh/']]) {
    const editions = ['finance-mcp', 'finance-mcp_zh']
    if (lang === 'zh') editions.reverse()
    for (const path of [home + 'readme/', 'docs/' + lang + '/agents/']) {
      const html = read(path + 'index.html')
      const links = [...html.matchAll(/href="[^"]*\/builtin\/skills\/([^/]+)\/SKILL\.md"/g)]
      assert.deepEqual(links.map(match => match[1]), editions, path)
      assert.ok(html.includes('<code>finance-mcp/SKILL.md</code>'), path)
    }
  }
})

test('README diagrams reflect the public catalog, recovery commands and Skill', async () => {
  const { readmeCatalog } = await import('../art.mjs')
  const rows = JSON.parse(read('data/en.json'))
  assert.equal(read('figure/readme-catalog.svg'), readmeCatalog(rows))
  for (const [lang,home] of [['en',''],['zh','zh/']]) {
    const path = home + 'readme/'
    const html = read(path + 'index.html')
    const examples = pages.get(path).blocks.flatMap(block => block.split('\n'))
    for (const [doc, prefix] of [
      ['tushare/overview', 'tushare_download '],
      ['tushare/overview', 'tushare_coverage '],
      ['tushare/overview', 'tushare_read '],
      ['downloads', 'market_coverage '],
      ['downloads', 'run config=operations.yaml market_download '],
      ['klines', 'market_read dataset=binance_daily '],
      ['field-notes', 'news_read source=cls start='],
    ]) {
      const commands = pages.get(`docs/${lang}/${doc}/`).blocks.flatMap(block => block.split('\n'))
      const matches = examples.filter(line => line.startsWith('finance-mcp ' + prefix))
      assert.ok(matches.length, prefix)
      for (const cmd of matches) assert.ok(commands.includes(cmd), cmd)
    }
    const positions = readmeFigures.map(name=>html.indexOf('figure/'+name))
    assert.ok(positions.every((pos,i)=>pos>=0 && (!i || pos>positions[i-1])))
    const quickstart = html.indexOf('<div class="code-block">')
    const skill = html.indexOf('/builtin/skills/')
    assert.ok(positions[1] < quickstart && quickstart < skill && skill < positions[2], path)
    assert.ok(html.includes(String(rows.length)))
    for (const guide of ['news','klines','tushare/overview','agents']) {
      assert.ok(pages.get(path).refs.some(([url])=>url==='docs/'+lang+'/'+guide+'/'),guide)
    }
  }
})

test('one Chinese handbook supplies both catalogs, the English index and search', async () => {
  const { matches } = await import('../assets/records.mjs')
  const guide = 'docs/zh/tushare/pitfalls/'
  const index = 'docs/en/tushare/pitfalls/'
  const links = pages.get(index).refs
  const cases = JSON.parse(read('search/zh.json')).filter(item => item.url.startsWith(guide + '#t'))
  const english = JSON.parse(read('search/en.json')).filter(item => item.url.startsWith(index + '#t'))
  assert.ok(cases.length)
  assert.deepEqual(english.map(x => x.section), cases.map(x => x.section))
  for (const lang of ['en', 'zh']) {
    const home = lang === 'zh' ? 'zh/' : ''
    const hero = read(home + 'index.html').split('id="replay"')[0]
    assert.ok(hero.includes(`docs/${lang}/tushare/pitfalls/">${cases.length} `), lang)
    const readme = pages.get(home + 'readme/')
    for (const prefix of ['', 't01-', 't21-']) {
      assert.ok(readme.refs.some(([path, id]) => path === guide && (prefix ? id.startsWith(prefix) : !id)), lang)
    }
    const catalog = JSON.parse(read('data/'+lang+'.json'))
    const directory = pages.get('docs/'+lang+'/sources/')
    assert.ok(pages.get('docs/'+lang+'/field-notes/').refs.some(([url]) => url === guide))
    const seen = new Set()
    for (const row of catalog) {
      for (const entry of row.cases ?? []) {
        const url = new URL(entry.url, new URL('docs/'+lang+'/', site))
        const anchor = decodeURIComponent(url.hash.slice(1))
        assert.equal(url.pathname, new URL(guide, site).pathname)
        for (const refs of [directory.refs, links]) {
          assert.ok(refs.some(([path, id]) => path === guide && id === anchor), entry.title)
        }
        assert.ok(matches(catalog, {q:entry.title.split(' ')[0]}).includes(row))
        seen.add(entry.title)
      }
    }
    assert.deepEqual(seen, new Set(cases.map(x => x.section)))
    assert.ok(matches(catalog,{q:'T06'}).some(row => row.id==='stk_mins'))
  }
})

test('every guide links to its code and each offline snapshot has a matching example', () => {
  for (const [lang,home] of [['en',''],['zh','zh/']]) {
    const landing = pages.get(home)
    const replay = pages.get(`docs/${lang}/replay/`)
    for (const page of pages.values()) {
      if (page.lang !== lang || page.tab === 'home') continue
      const html = read(page.path+'index.html')
      const key = html.match(/<article data-page="([^"]+)"/)[1]
      assert.ok(html.includes('/blob/main/'+implementation[key]+'"'),key)
    }
    for (const [time,answer] of [['10:02','insufficient_history'],['10:05','Original'],['10:10','Correction']]) {
      assert.ok(replay.blocks.some(block=>block.includes(time+' '+answer)))
      assert.ok(landing.blocks.includes(`finance-mcp news_read source=cls as_of=2026-12-15T${time}:00+08:00`))
      assert.ok(read(home+'index.html').includes(`<strong>${answer}</strong>`))
    }
    assert.ok(landing.refs.some(([path])=>path===replay.path))
    assert.ok(landing.blocks.includes('finance-mcp news_read source=cls limit=5'))
  }
  const diagram = read('figure/readme-catalog.svg')
  for (const label of ['news_read','market_coverage','10:03','10:09','12:03 UTC']) assert.ok(diagram.includes(label))
  assert.match(diagram,/@media\(prefers-reduced-motion:no-preference\)/)
  assert.match(diagram,/@keyframes deliver/)
})
