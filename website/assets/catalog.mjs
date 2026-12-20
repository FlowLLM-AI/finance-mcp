import {matches, renderRecords} from './records.mjs'

const element = document.querySelector('[data-catalog]')
const root = document.documentElement
const lang = root.lang.slice(0,2)
const t = (en,zh) => lang==='zh' ? zh : en
const guide = root.dataset.root+'docs/'+lang+'/'
const find = key => element.querySelector(key)
const field = find('input')
const buttons = element.querySelectorAll('[data-group]')
const [type,market] = element.querySelectorAll('select')
const size = Number(element.dataset.size)
const groups = {
  news: {backfill:t('Date backfill','按日期回补'),rolling:t('Rolling feed','滚动更新')},
  market: {'1m':t('Minutes','分钟线'),'1d':t('Daily','日线'),spot:t('Spot','快照'),live:t('Live queries','支持实时')},
  tushare: {dedicated:t('Dedicated','专用'),general:t('General','通用'),live:t('Live','实时'),history:t('Historical','历史')}
}
const markets = {a_stock:t('A-shares','A 股'),a_etf:'ETF',a_index:t('Indices','指数'),hk:t('Hong Kong','港股'),us:t('US','美股'),global:t('Global','全球指数')}
function options(select,choices,label) {
  select.replaceChildren(new Option(label,''),...Object.entries(choices).map(([key,text])=>new Option(text,key)))
}
options(market,markets,t('All markets','全部市场'))
let group = 'all', page = 1, rows
const directory = new URL(guide+'sources/',location.href)
const locale = document.querySelector('.locale')
const other = new URL(locale.href)
function setGroup(name) {
  group = [...buttons].some(b=>b.dataset.group===name) ? name : 'all'
  for (const b of buttons) b.setAttribute('aria-pressed',String(group===b.dataset.group))
  find('.refine').hidden = !groups[group]
  options(type,groups[group] || {},t('All types','全部类型'))
  market.hidden = group!=='tushare'
  market.value = ''
}
function sync(id='') {
  const url = new URL(location.href)
  for (const [key,value] of Object.entries({group:group==='all'?'':group,q:field.value,type:type.value,market:market.value,page:page>1?page:''})) {
    if (value) url.searchParams.set(key,value)
    else url.searchParams.delete(key)
  }
  url.hash = id || (location.hash && !rows.some(r=>'#'+r.id===location.hash)?location.hash:'')
  history.replaceState(null,'',url)
  other.search = url.search
  other.hash = url.hash
  locale.href = other.href
  if (find('[data-all]')) {
    directory.search = url.search
    directory.searchParams.delete('page')
    directory.hash = id
    find('[data-all]').href = directory.href
  }
}
function render(id='',scroll=false) {
  const filtered = matches(rows,{group,q:field.value,type:type.value,market:market.value})
  const count = filtered.length
  const item = filtered.findIndex(r=>r.id===id)
  if (item>=0) page = Math.floor(item/size)+1
  page = Math.max(1,Math.min(page,Math.ceil(count/size)))
  const first = (page-1)*size
  find('.records').innerHTML = renderRecords(filtered.slice(first,first+size),t,guide)
  find('output').textContent = count ? `${first+1}–${Math.min(count,first+size)} / ${count}` : '0'
  find('[data-prev]').disabled = page===1
  find('[data-next]').disabled = first+size>=count
  const target = item<0?null:document.getElementById(id)
  if (target) target.open = true
  sync(target?.id)
  if (scroll) (target || element).scrollIntoView({block:'start'})
}
function restore(initial=false) {
  const params = new URLSearchParams(location.search)
  const typed = initial && field.value && field.value!==params.get('q')
  if (!typed) field.value = params.get('q') || ''
  setGroup(params.get('group'))
  type.value = params.get('type') || ''
  market.value = group==='tushare' ? params.get('market')||'' : ''
  page = typed ? 1 : Number.parseInt(params.get('page'),10) || 1
  return typed ? '' : location.hash.slice(1)
}
async function start() {
  // Controls can receive input before the catalog request finishes.
  let id = restore(true)
  function change() {
    page = 1
    id = ''
    if (rows) render()
  }
  for (const b of buttons) b.onclick=()=>{setGroup(b.dataset.group); change()}
  field.oninput = type.onchange = market.onchange = change
  find('[data-reset]').onclick = ()=>{setGroup('all');field.value='';change();field.focus()}
  addEventListener('hashchange',()=>{
    id = restore()
    if (rows) render(id,rows.some(r=>r.id===id))
  })
  const response = await fetch(root.dataset.root+'data/'+lang+'.json')
  if (!response.ok) throw Error('catalog unavailable')
  rows = await response.json()
  render(id,rows.some(r=>r.id===id))
  find('[data-prev]').onclick = ()=>{page--;render('',true)}
  find('[data-next]').onclick = ()=>{page++;render('',true)}
  element.addEventListener('toggle',event=>{
    const row = event.target
    if (!row.matches('.record') || !row.isConnected) return
    if (row.open) {
      for (const other of element.querySelectorAll('.record[open]')) if (other!==row) other.open=false
      sync(row.id)
    } else if ('#'+row.id===location.hash) sync()
  },true)
  addEventListener('keydown',event=>{
    if (event.key==='/' && !event.target.matches('input,textarea,select') && !document.querySelector('dialog[open]')) {
      event.preventDefault()
      field.focus()
    }
  })
}
start().catch(()=>{find('output').textContent=t('Cannot load filters. Reload to retry.','筛选暂不可用，请刷新后重试。')})
