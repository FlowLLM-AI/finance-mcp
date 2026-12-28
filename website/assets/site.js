const root = document.documentElement
const translate = (en, zh) => root.lang === 'en' ? en : zh
const select = selector => document.querySelector(selector)
const all = selector => [...document.querySelectorAll(selector)]

const theme = select('.theme')
theme.setAttribute('aria-checked', String(root.dataset.theme === 'dark'))
theme.onclick = () => {
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'
  theme.setAttribute('aria-checked', String(root.dataset.theme === 'dark'))
  try { localStorage.setItem('finance-mcp-theme', root.dataset.theme) } catch {}
}

const drawer = select('#drawer')
const toggle = select('.menu-button')
function setMenu(open) {
  drawer.hidden = !open
  toggle.setAttribute('aria-expanded', String(open))
}
toggle.onclick = () => setMenu(drawer.hidden)
matchMedia('(max-width:959px)').onchange = () => setMenu(false)

// Share collapsed groups between the drawer and desktop within the active tab.
const groups = all('main .sidebar details')
const mobileGroups = all('#drawer .sidebar details')
groups.forEach((group, i) => {
  const pair = [group, mobileGroups[i]]
  const key = 'sidebar:' + root.dataset.tab + ':' + i
  let closed = false
  try { closed = sessionStorage.getItem(key) === 'closed' } catch {}
  const showCurrent = !!group.querySelector('[aria-current]')
  for (const item of pair) {
    item.open = !closed || showCurrent
    item.ontoggle = () => {
      for (const other of pair) other.open = item.open
      try { sessionStorage.setItem(key, item.open ? 'open' : 'closed') } catch {}
    }
  }
})

let timer
document.addEventListener('click', async event => {
  const button = event.target.closest('.copy-code')
  if (!button) return
  const source = button.closest('.code-block').querySelector('code')
  const status = select('#status')
  try {
    await navigator.clipboard.writeText(source.textContent)
    button.classList.add('done')
    setTimeout(() => button.classList.remove('done'), 1800)
    status.textContent = translate('Copied', '已复制')
  } catch {
    getSelection().selectAllChildren(source)
    status.textContent = translate('Press Ctrl/Cmd + C to copy', '按 Ctrl / ⌘ + C 复制')
  }
  clearTimeout(timer)
  timer = setTimeout(() => { status.textContent = '' }, 1800)
})

const dialog = select('dialog')
const input = dialog.querySelector('input')
const results = select('.results')
let index, catalog, filterRows
let current = 0
function message(text) {
  const paragraph = document.createElement('p')
  paragraph.textContent = text
  results.replaceChildren(paragraph)
}
function search() {
  if (!index) return
  const words = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const matches = []
  for (const entry of index) {
    if (!words.length && entry.section) continue
    const title = (entry.title + ' ' + entry.section).toLowerCase()
    const body = entry.text.toLowerCase()
    if (!words.every(word => title.includes(word) || body.includes(word))) continue
    const score = words.reduce((n, word) => n + (title.includes(word) ? 10 : 0) + (entry.section.toLowerCase() === word ? 15 : 0), 0)
    matches.push({ ...entry, score })
  }
  const datasets = words.length ? filterRows(catalog,{q:input.value}).slice(0,6) : []
  if (!matches.length && !datasets.length) return message(translate('No results. Try another keyword.', '没有匹配结果，换个关键词试试。'))
  current = 0
  results.replaceChildren()
  const data = datasets.map(row => ({
    url:'docs/'+root.lang.slice(0,2)+'/sources/?group='+row.group+'#'+row.id,
    title:row.id, section:row.title, text:row.scope+' · '+row.access
  }))
  function section(label,items) {
    if (!items.length) return
    const heading = document.createElement('div')
    heading.className = 'eyebrow'
    heading.textContent = label
    results.append(heading)
    for (const match of items) addResult(match)
  }
  section(translate('Data','数据'),data)
  section(translate('Docs','文档'),matches.sort((a,b)=>b.score-a.score).slice(0,24))
  function addResult(match) {
    const a = document.createElement('a')
    a.href = root.dataset.root + match.url
    a.textContent = [match.title, match.section].filter(Boolean).join(' › ')
    const excerpt = document.createElement('small')
    const start = Math.max(0, match.text.toLowerCase().indexOf(words[0]) - 30)
    excerpt.textContent = (start ? '…' : '') + match.text.slice(start, start + 115) + (match.text.length > start + 115 ? '…' : '')
    a.append(excerpt)
    a.onclick = () => dialog.close()
    results.append(a)
  }
  results.scrollTop = 0
  results.querySelector('a').classList.add('selected')
}

async function openSearch() {
  setMenu(false)
  if (!dialog.open) dialog.showModal()
  input.select()
  if (!index) {
    message(translate('Loading…', '加载中…'))
    try {
      const lang = root.lang.slice(0,2)
      async function json(path) {
        const response = await fetch(root.dataset.root + path)
        if (!response.ok) throw Error(response.status)
        return response.json()
      }
      const records = await import('./records.mjs')
      filterRows = records.matches
      const loaded = await Promise.all([json('search/'+lang+'/index.json'),json('data/'+lang+'.json')])
      index = loaded[0]
      catalog = loaded[1]
    } catch {
      message(translate('Search unavailable. Please reopen to retry.', '搜索暂不可用，请重新打开重试。'))
      return
    }
  }
  search()
}
select('.search-btn').onclick = openSearch
input.oninput = search
dialog.onclick = event => { if (event.target === dialog) dialog.close() }
input.onkeydown = event => {
  if (event.isComposing || !['ArrowUp', 'ArrowDown', 'Enter'].includes(event.key)) return
  event.preventDefault()
  const links = results.querySelectorAll('a')
  if (!links.length) return
  if (event.key === 'Enter') return links[current].click()
  links[current].classList.remove('selected')
  current = (current + (event.key === 'ArrowUp' ? -1 : 1) + links.length) % links.length
  links[current].classList.add('selected')
  links[current].scrollIntoView({ block:'nearest' })
}
if (!/Mac|iPhone|iPad/.test(navigator.platform)) select('kbd').textContent = 'Ctrl K'
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !event.isComposing) {
    if (dialog.open) {
      event.preventDefault()
      dialog.close()
    }
    setMenu(false)
  }
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k' && !select('.figure-viewer[open]')) {
    event.preventDefault()
    openSearch()
  }
})

const toc = all('aside a[href^="#"]')
if (toc.length) {
  const heads = toc.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))))
  let active
  function highlight() {
    let next = heads.findLastIndex(h => h.getBoundingClientRect().top < 135)
    if (innerHeight + scrollY >= root.scrollHeight - 2) next = heads.length - 1
    if (next === active) return
    toc[active]?.removeAttribute('aria-current')
    toc[next]?.setAttribute('aria-current', 'location')
    active = next
  }
  window.addEventListener('scroll', highlight, { passive:true })
  highlight()
}
const side = select('main .sidebar a[aria-current]')
if (side) {
  const sidebar = side.closest('.sidebar')
  if (side.offsetTop + side.offsetHeight > sidebar.clientHeight) {
    sidebar.scrollTop = side.offsetTop - sidebar.clientHeight / 2
  }
}

// Keep long parameter tables readable on narrow screens.
for (const table of all('article table')) {
  const headings = table.tHead?.rows[0].cells
  if (!headings || headings.length < 3) continue
  for (const row of table.tBodies[0].rows) {
    for (const cell of row.cells) cell.dataset.label = headings[cell.cellIndex].textContent
  }
  table.classList.add('stackable')
}

// Keep the Markdown image usable on its own, including on GitHub.
const diagrams = all('article p > img:only-child')
if (diagrams.length) {
  const viewer = document.createElement('dialog')
  viewer.className = 'figure-viewer'
  viewer.innerHTML = '<header><span></span><button class="fit" type="button"></button><button type="button">×</button></header><div tabindex="0"><img alt=""></div>'
  const [fit, close] = viewer.querySelectorAll('button')
  const preview = viewer.querySelector('img')
  const viewport = viewer.querySelector('div')
  close.setAttribute('aria-label', translate('Close', '关闭'))
  function fitWidth(enabled) {
    preview.classList.toggle('fit-width', enabled)
    fit.textContent = enabled ? translate('Actual size', '原始大小') : translate('Fit width', '适应宽度')
    viewport.scrollTo(0, 0)
  }
  fit.onclick = () => fitWidth(!preview.classList.contains('fit-width'))
  close.onclick = () => viewer.close()
  viewer.onclick = event => { if (event.target === viewer) viewer.close() }
  document.body.append(viewer)
  for (const image of diagrams) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'diagram'
    button.setAttribute('aria-haspopup', 'dialog')
    image.replaceWith(button)
    button.append(image, translate('Enlarge diagram', '放大查看'))
    button.onclick = () => {
      viewer.querySelector('span').textContent = image.alt
      viewer.setAttribute('aria-label', image.alt)
      preview.src = image.src
      preview.alt = image.alt
      fitWidth(false)
      viewer.showModal()
    }
  }
}
