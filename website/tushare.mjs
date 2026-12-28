import { readFileSync, writeFileSync } from 'node:fs'
import { parse } from 'csv-parse/sync'
import { parse as yaml } from 'yaml'
import { escape, icon } from '@flowllm-ai/docs'
import { schedule, track, timeLabel, clock, marketForGroup } from './assets/timeline.mjs'

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')
const catalog = yaml(read('finance_mcp/plugins/tushare/resources/catalog.yaml'))
const defaults = yaml(read('finance_mcp/plugins/tushare/plugin.yaml'), {merge: true}).defaults
const csvPath = new URL('../docs/data/tushare.csv', import.meta.url)
const [header, ...rows] = parse(readFileSync(csvPath, 'utf8'))
const refresh = process.argv.includes('--refresh-catalog')

// Keep editorial columns in the CSV. Derive all request metadata from the package.
function requestColumns(name, api) {
  return [
    api.endpoint ?? name, api.live ? '是' : '否', api.date ?? '', api.pages ? '是' : '否',
    api.params.join(' '), api.docs.map(id => `https://tushare.pro/document/2?doc_id=${id}`).join(' '),
  ]
}
export const groups = schedule()
const jobs = Object.values(defaults.schedules).filter(timer => timer.enabled !== false)
const steps = jobs.flatMap(timer => defaults.jobs[timer.job].steps.map(step => step.settings))
const scheduled = new Set(steps.flatMap(step => step.batch?.datasets ?? []))
const realtime = new Set(steps.filter(step => step.market).map(step => step.market))
if (jobs.length !== 13 || jobs.some(timer => timer.timezone !== "Asia/Shanghai")) throw Error('Check Tushare default schedules')
export const entries = rows.map(row => {
  const [id, name, , , , , group, , market, path, purpose] = row
  const api = catalog[name]
  const automatic = id && name !== 'rt_k' && name !== 'rt_etf_k'
  if (!api || row.length !== 18 || !/^[a-zA-Z0-9_]+$/.test(name) ||
      (automatic && !(api.live ? realtime.has(market) : scheduled.has(name))) ||
      (automatic ? !groups.some(([key]) => key === group) : group)) {
    throw Error('Tushare documentation mismatch for ' + name)
  }
  const columns = requestColumns(name, api)
  if (!refresh && columns.some((value, i) => row[11 + i] !== value)) {
    throw Error(`Stale Tushare metadata for ${name}. Run npm run catalog --prefix website`)
  }
  row.splice(11, columns.length, ...columns)
  return {id, name, group, market, path, endpoint:columns[0], api, purpose, category:row[17]}
})
if (entries.length !== Object.keys(catalog).length || new Set(entries.map(e=>e.name)).size !== entries.length ||
    entries.filter(e=>e.id).length !== 55 || new Set(entries.map(e=>e.group).filter(Boolean)).size !== groups.length) {
  throw Error('Check Tushare API names and groups')
}

if (refresh) {
  const quote = value => /[",\r\n]/.test(value) ? '"' + value.replaceAll('"','""') + '"' : value
  writeFileSync(csvPath, [header, ...rows].map(row => row.map(quote).join(',')).join('\n') + '\n')
}

function controls(t, inputs) {
  return `<form class="ts-controls" hidden>
    <label>${icon('search')}<input type="search" aria-label="${t('API name or ID','接口名或编号')}" placeholder="${t('API name or ID','接口名或编号')}"></label>
    ${inputs.map(([label,options]) => `<select aria-label="${label}">${options.map(([value,text])=>`<option value="${escape(value)}">${escape(text)}</option>`).join('')}</select>`).join('')}
    <button type="reset">${icon('reset')}${t('Reset','重置')}</button></form>`
}

function results(t, heading, list) {
  return `<div class="ts-results">${heading}
    <div class="ts-empty" hidden>${icon('search')}${t('No matches. Try another API or reset the filters.','没有匹配结果，请更换接口或重置筛选条件。')}</div>
    ${list}</div>`
}

function catalogView(t) {
  const markets = ['a_stock','a_etf','a_index','hk','us','global']
  const form = controls(t, [
    [t('Market','市场'), [['',t('All markets','全部市场')], ...markets.map(code => [code,code])]],
    [t('Type','类型'), [['',t('All types','全部类型')], ['special',t('Dedicated','专用')], ['general',t('General','通用')]]],
    [t('Mode','模式'), [['',t('All modes','全部模式')], ['live',t('Live','实时')], ['history',t('Historical','离线')]]]
  ])
  const list = entries.map(({id,name,group,market,path,endpoint,api}) => {
    const label = groups.find(g=>g[0]===group)
    const mode = api.live ? t('Live','实时') : t('Historical','离线')
    const docs = api.docs.map(n=>`<a href="https://tushare.pro/document/2?doc_id=${n}">#${n}</a>`).join(' ')
    return `<details class="ts-entry" id="api-${name}" data-search="${id} ${name}" data-filters="${market} ${id ? 'special' : 'general'} ${api.live ? 'live' : 'history'}">
      <summary><strong>${icon('next')}${name}</strong><span>${market || t('General','通用')}</span><small>${mode}</small></summary>
      <div><dl>
      ${label ? `<dt>${t('Schedule','执行时间线')}</dt><dd><a href="../schedule/?api=${name}">${id} · ${t(label[1],label[0])} ${icon('arrow')}</a></dd>` : ''}
      <dt>${t('Provider','上游')}</dt><dd><code>${escape(endpoint)}</code> ${docs}</dd>
      ${api.params.length ? `<dt>${t('Parameters','请求参数')}</dt><dd>${api.params.map(p=>`<code>${escape(p)}</code>`).join(' ')}</dd>` : ''}
      ${path ? `<dt>${t('Storage','存储路径')}</dt><dd>${escape(path.replaceAll('、',' / '))}</dd>` : ''}
      </dl></div></details>`
  }).join('')
  const heading = `<div class="ts-columns"><span>${t('API','接口')} <output aria-live="polite"></output></span>
    <span>${t('Market','市场')}</span><span>${t('Mode','模式')}</span></div>`
  return `<section class="ts-explorer ts-catalog">${form}${results(t,heading,list)}</section>`
}

function timelineView(t) {
  const times = [...new Set([true,false].flatMap(open=>[true,false].flatMap(winter=>
    schedule(open,winter).flatMap(g=>g[2]))))].sort((a,b)=>a-b).map(clock)
  const form = controls(t, [
    [t('Mainland','A 股日历'), [['open',t('Mainland open','A 股交易日')],['closed',t('Mainland closed','A 股休市日')]]],
    [t('US open','美股开盘'), [['winter',t('US opens 22:30','美股 22:30')],['summer',t('US opens 21:30','美股 21:30')]]],
    [t('Time','北京时间'), [['',t('All times','全部时点')],...times.map(s=>[s,s])]]
  ])
  const views = [['timeline',t('Timeline','时间线')],['list',t('List','列表')]]
  const ticks = Array.from({length:9}, (_,i) => `<span style="left:${i*12.5}%">${clock(i*180).slice(0,2)}<b>:00</b></span>`).join('')
  const heading = `<div class="ts-heading">
    <strong>${icon('clock')}${t('Beijing time','北京时间')}<small>UTC+8</small></strong>
    <span class="ts-window">${t('Protected','盘中保护')} 09:20–15:10</span>
    <div class="ts-views" role="group" aria-label="${t('Schedule view','显示方式')}" hidden>
      ${views.map(([view,label])=>`<button type="button" aria-label="${label}" title="${label}" aria-pressed="${view==='timeline'}" data-view="${view}">${icon(view)}</button>`).join('')}
    </div></div>
    <div class="ts-columns"><span>${t('Groups','任务组')} <output aria-live="polite"></output></span>
      <div class="ts-axis" aria-hidden="true">${ticks}</div><span class="ts-list-label">${t('Request times','计划请求时点')}</span></div>`
  const list = groups.map(([zh,en,points],i)=>{
    const apis = entries.filter(e=>e.group===zh)
    return `<details class="ts-entry" data-market="${marketForGroup(i)}" data-search="${apis.map(e=>e.id+' '+e.name).join(' ')}">
      <summary><strong>${icon('next')}${t(en,zh)}</strong>
        <span class="ts-track" aria-hidden="true">${track(points)}</span>
        <span class="ts-times">${timeLabel(points,t(false,true))}</span></summary>
      <div>${apis.map(e=>`<a href="../catalog/#api-${e.name}">${e.name}${icon('arrow')}</a>`).join('')}</div></details>`
  }).join('')
  return `<section class="ts-explorer ts-schedule">${form}${results(t,heading,list)}</section>`
}

export function enhance(page) {
  if (['tushare/catalog.md','tushare/schedule.md'].includes(page.key)) {
    const icons = page.key === 'tushare/catalog.md' ? ['download','timeline','file'] : ['timeline','sliders','http']
    page.article = page.article.replace(/<p>(<a .*?)<\/p>/, (_, links) =>
      `<p class="ts-links">${links.replaceAll('</a> · <a ', '</a><a ').replace(/<a [^>]+>/g,
        tag => tag + icon(icons.shift() || 'file'))}</p>`)
  }
  if (page.key === 'tushare/catalog.md') {
    const next = page.article.indexOf('<h2 ', page.article.indexOf('<h2 ') + 1)
    const end = next < 0 ? page.article.length : next
    page.article = page.article.slice(0, end) + catalogView(page.t) + page.article.slice(end)
    for (const {name,api} of entries) page.search.push({title:page.title,section:name,url:page.url+'#api-'+name,text:api.params.join(' ')})
  }
  if (page.key === 'tushare/schedule.md') {
    page.article = page.article.replace('<h2 ', timelineView(page.t)+'<h2 ')
  }
}
