import { icon, escape, repo } from './ui.mjs'
import { landing } from './landing.mjs'

function navigation(page, peers, alternate, link) {
  const { t, root } = page
  const tabs = peers.filter((p, i) => p.file && p.tab !== peers[i - 1]?.tab).map(p =>
    `<a href="${link(p.key)}" ${p.tab === page.tab ? 'aria-current="true"' : ''}>${escape(p.tabTitle)}</a>`).join('')
  const search = t('Search docs', '搜索文档')
  const scope = t('Search data and docs','搜索数据和文档')
  const language = t('Switch to Simplified Chinese', '切换到英文')
  return `<a class="skip" href="#main">${t('Skip to content', '跳到正文')}</a>
    <header class="navbar"><div class="nav-inner">
      <a class="brand" href="${link('home')}"><img width="31" height="31" alt="" src="${root}${page.brand.mark}">Finance MCP</a>
      <div class="search-area"><button class="search-btn" type="button" aria-label="${scope}" aria-haspopup="dialog">
        ${icon('search')}<span>${search}</span><kbd>⌘ K</kbd></button></div>
      <nav class="tabs" aria-label="${t('Documentation', '文档导航')}">${tabs}</nav>
      <div class="tools">
        <a class="locale" ${alternate} aria-label="${language}" title="${language}">${icon('language')}</a>
        <button class="theme" type="button" role="switch" aria-checked="false" aria-label="${t('Dark mode', '深色模式')}"><span>${icon('sun')}${icon('moon')}</span></button>
        <a class="repo" aria-label="GitHub" href="${repo}">${icon('github')}</a>
        <button class="menu-button" type="button" aria-label="${t('Menu', '目录')}" aria-expanded="false" aria-controls="drawer">
          ${icon('menu')}${icon('close')}</button>
      </div></div>
    </header>
    <div id="drawer" hidden>
      <nav aria-label="${t('Documentation', '文档导航')}">${tabs}<a href="${link('home')}">${t('Home', '首页')}</a><a href="${repo}">GitHub ${icon('external')}</a></nav>
      ${page.file ? sidebar(page, peers.filter(p => p.tab === page.tab)) : ''}
    </div>
    <dialog aria-label="${scope}">
      <form method="dialog">${icon('search')}<input aria-label="${scope}" placeholder="${scope}…" autocomplete="off" type="search" autofocus>
        <button aria-label="${t('Close', '关闭')}">Esc</button></form>
      <div class="results" aria-live="polite"></div>
    </dialog>
    <div id="status" role="status"></div>`
}

function sidebar(page, peers) {
  const groups = Object.groupBy(peers, p => p.group)
  const section = ([label, entries]) => {
    const links = entries.map(p => {
      const title = p.key === 'index.md' ? page.t('Documentation overview', '文档导览') : p.title
      return `<a href="${page.root}${p.url}"${p === page ? ' aria-current="page"' : ''}>${escape(title)}</a>`
    })
    return `<details open><summary>${escape(label)}${icon('next')}</summary>${links.join('')}</details>`
  }
  return `<nav class="sidebar" aria-label="${escape(page.tabTitle)}">${Object.entries(groups).map(section).join('')}</nav>`
}

// Guide shortcuts use the same IDs and access metadata as the searchable catalog.
const related = {
  'news.md':['cls','nbs','fed','ecb','hkma','chinanews','coindesk'],
  'calendars.md':['nbs_calendar','fomc_calendar'],
  'klines.md':['binance_daily','binance_1min'],
  'commodities.md':['wti_daily','metals_spot','metals_daily'],
  'tushare/overview.md':['daily','fund_daily','index_daily','hk_daily','us_daily','index_global'],
  'tushare/stocks.md':['trade_cal','stock_basic','daily','adj_factor','stk_mins_1min'],
  'tushare/etf.md':['etf_basic','fund_daily','fund_adj','etf_mins'],
  'tushare/indices.md':['index_daily','index_dailybasic','index_weight','sw_daily'],
  'tushare/hk.md':['hk_tradecal','hk_basic','hk_daily','hk_daily_adj'],
  'tushare/us-global.md':['us_tradecal','us_daily','us_etf_daily','index_global'],
  'tushare/realtime.md':['rt_k','rt_min','rt_etf_k','rt_etf_min']
}
function guideLinks(page) {
  const {key,catalog,t,root,lang} = page
  if (!related[key]) return page.article
  const links = related[key].map(id=>{
    const row = catalog.find(r=>r.id===id)
    if (!row) throw Error('Unknown guide dataset '+id)
    return `<a title="${escape(row.title+' · '+row.access)}" href="${root}docs/${lang}/sources/?group=${row.group}#${id}">${id} ${icon('next')}</a>`
  }).join('')
  return page.article.replace('</p>', `</p><div class="guide-links"><strong>${t('Look up','查接口')}</strong>${links}</div>`)
}

function reader(page, peers) {
  const { t, root, title, file, toc } = page
  const heading = page.key === 'readme' ? `<img src="${root}${page.brand.logo}" alt="Finance MCP">` : escape(title)
  const i = peers.indexOf(page)
  const adjacent = (p, label) => p?.file ? `<a href="${root}${p.url}"><small>${label}</small>${escape(p.title)}</a>` : '<span></span>'
  const source = `<a class="source" href="${repo}/blob/main/${file}">${t('Page source', '文档源码')}${icon('external')}</a>
    <a class="source" href="${repo}/blob/main/${page.implementation}">${t('Implementation', '相关实现')}${icon('external')}</a>`
  return `<main id="main" class="docs">
    ${sidebar(page, peers)}
    <article data-page="${page.key}">
      <div class="doc-title"><a class="eyebrow" href="${root}${peers[0].url}">${escape(page.tabTitle)}</a><h1>${heading}</h1></div>
      ${guideLinks(page)}${source}
      <nav class="pager">${adjacent(peers[i - 1], t('Previous', '上一篇'))}${adjacent(peers[i + 1], t('Next', '下一篇'))}</nav>
    </article>
    <aside><strong>${t('On this page', '本页目录')}</strong>
      ${toc.filter(h => h.tag === 'h2').map(h => `<a href="#${h.id}">${escape(h.title)}</a>`).join('')}
      ${source}</aside>
  </main>`
}

export function renderPage(page, peers, other) {
  const { t, root, lang, file } = page
  const alternate = `hreflang="${other.lang}" href="${root}${other.url || './'}"`
  function link(key) {
    const target = peers.find(p => p.key === key)
    if (!target) throw Error('Missing page ' + key)
    return root + (target.url || './')
  }
  const description = page.search?.[0].text.trim().slice(0, 175) || peers.find(p => p.key === 'readme').tagline
  const title = file ? escape(page.title) + ' · Finance MCP' : 'Finance MCP — ' + escape(description.replace(/[.。]$/, ''))
  return `<!doctype html>
<html lang="${lang === 'zh' ? 'zh-CN' : 'en'}" data-root="${root}" data-tab="${page.tab}" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${title}</title>
  <meta name="author" content="${escape(page.author)}">
  <meta name="description" content="${escape(description)}">
  <meta name="keywords" content="${escape(page.keywords)}">
  <link rel="icon" type="image/svg+xml" href="${root}${page.brand.mark}">
  <link rel="alternate" ${alternate}>
  <link rel="preload" href="${root}assets/geist.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="${root}assets/space-grotesk.woff2" as="font" type="font/woff2" crossorigin>
  <script>try { if (localStorage.getItem('finance-mcp-theme') === 'dark') document.documentElement.dataset.theme = 'dark' } catch {}</script>
  <link rel="stylesheet" href="${root}assets/base.css">
  <link rel="stylesheet" href="${root}assets/${file ? 'docs' : 'landing'}.css">
  <script defer src="${root}assets/site.js"></script>
  ${!file || page.key === 'sources.md' ? `<link rel="stylesheet" href="${root}assets/catalog.css">
  <script type="module" src="${root}assets/catalog.mjs"></script>` : ''}
  ${['tushare/catalog.md','tushare/schedule.md'].includes(page.key) ? `<link rel="stylesheet" href="${root}assets/tushare.css">
  <script type="module" src="${root}assets/tushare.mjs"></script>` : ''}
  ${file ? '' : `<script defer src="${root}assets/landing.js"></script>`}
</head>
<body>
  ${navigation(page, peers, alternate, link)}
  ${file ? reader(page, peers.filter(p => p.tab === page.tab)) : landing(page, peers, link)}
  <footer><div><a class="brand" href="${link('home')}"><img src="${root}${page.brand.mark}" width="27" height="27" alt="">Finance MCP</a>
    <span>${escape(page.author)} · <a href="${repo}/blob/main/LICENSE">Apache 2.0</a></span>
    <a href="${link('index.md')}">${t('Docs', '文档')}</a><a href="${link('tools.md')}">${t('Tools', '工具')}</a><a href="${link('readme')}">README</a>
    <a href="${link('contributing.md')}">${t('Contributing', '参与贡献')}</a><a href="${repo}">GitHub ${icon('external')}</a>
  </div></footer>
</body></html>\n`
}
