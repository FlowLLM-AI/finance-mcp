// Join public metadata only. The website never opens a workspace or reads credentials.
import { readFileSync } from 'node:fs'
import { parse } from 'yaml'
import { entries, groups } from './tushare.mjs'
import { renderRecords, categories } from './assets/records.mjs'
import { escape, icon } from '@flowllm-ai/docs'

const read = name => readFileSync(new URL('../finance_mcp/' + name, import.meta.url), 'utf8')
const news = JSON.parse(read('plugins/news/resources/catalog.json'))
const market = JSON.parse(read('plugins/market/resources/catalog.json'))
const scheduled = ['news', 'market'].flatMap(kind => {
  const { jobs, schedules } = parse(read(`plugins/${kind}/plugin.yaml`), { merge: true }).defaults
  return Object.entries(schedules).filter(([,timer]) => timer.enabled !== false)
    .map(([id,timer]) => ({
      id, plugin: `finance-${kind}`, cron: timer.cron, timezone: timer.timezone,
      targets: jobs[timer.job].steps.flatMap(({settings: {batch}}) => batch.sources ?? batch.datasets ?? [batch.dataset])
    }))
})
const coverage = new Set(scheduled.flatMap(job=>job.targets))
const names = [...Object.keys(news), ...Object.keys(market)]
for (const [id,spec] of Object.entries(news)) {
  const poll = scheduled.find(job => job.id === 'news_poll_cron')?.targets.includes(id)
  const calendar = scheduled.find(job => job.id === 'news_calendar_cron')?.targets.includes(id)
  if (poll === calendar || poll !== (spec.interval_minutes !== null)) throw Error('Check polling mode for '+id)
}
if (scheduled.some(job => job.timezone !== 'Asia/Shanghai') || scheduled.length !== 6 || coverage.size !== names.length || names.some(name => !coverage.has(name))) {
  throw Error('News and market schedules disagree with the public catalog')
}

// Only the daily and fixed minute intervals in the plugin manifests have a display format.
export function timetable(t) {
  const labels = {
    market_minutes_cron:t('BTC minutes','BTC 分钟线'),
    news_poll_cron:t('Check feeds due','检查到期新闻源'),
    market_spot_cron:t('Metal snapshots','金银快照'),
    market_daily_cron:t('BTC daily, plus oil and metals from 08:05','BTC 日线，08:05 起补油价和金银'),
    news_calendar_cron:t('Release calendars','更新发布日历'),
    market_check_cron:t('BTC coverage and daily check','核对 BTC 分钟与日线')
  }
  return scheduled.map(job => {
    const [minute,hour,...days] = job.cron.split(' ')
    if (!labels[job.id] || days.join(' ') !== '* * *') throw Error('Check schedule display for '+job.id)
    const interval = hour === '*' && (minute==='*' ? 1 : Number(minute.match(/^\*\/(\d+)$/)?.[1]))
    const daily = /^\d+$/.test(minute) && /^\d+(,\d+)*$/.test(hour)
    if (!interval && !daily) throw Error('Unsupported schedule '+job.cron)
    const times = interval ? [] : hour.split(',').map(h => h.padStart(2,'0')+':'+minute.padStart(2,'0'))
    const cadence = interval ? t('Every '+interval+' min','每 '+interval+' 分钟') : times.join(' · ')
    return {...job, times, cadence, label:labels[job.id]}
  })
}

const requests = {
  '日期或区间':'Date or range', '交易日':'Trading day', '其他条件':'Other parameters',
  '公告或发布日':'Release date', '报告期':'Report period', '周月季年':'Period',
  '频率':'Frequency', '实时':'Live'
}

const featured = ['cls', 'nbs_calendar', 'binance_daily', 'wti_daily', 'daily', 'rt_etf_k']
const markets = {
  a_stock: ['A-shares','A 股'], a_etf: ['China ETFs','境内 ETF'], a_index: ['China indices','境内指数'],
  hk: ['Hong Kong','港股'], us: ['US','美股'], global: ['Global indices','全球指数']
}
const labels = {
  daily: ['A-share daily bars','A 股日线'], rt_etf_k: ['Live ETF quotes','ETF 实时报价'],
  trade_cal: ['Trading calendar','交易日历'], stock_basic: ['Stock directory','股票名单'],
  cn_cpi: ['China CPI','中国 CPI'], index_weight: ['Index weights','指数权重'],
  us_tycr: ['US Treasury yields','美债收益率'], anns_d: ['Company notices','上市公司公告']
}

function localizedRecords(t) {
  const rows = []
  const free = t('No provider key','无需上游密钥')
  for (const [id, spec] of Object.entries(news)) {
    const minutes = spec.interval_minutes
    const group = minutes ? 'news' : 'calendar'
    const precision = {day:t('Date only','仅日期'), minute:t('Minute','分钟精度'), second:t('Second','秒级')}[spec.time_precision]
    const cadence = minutes ? t('Every '+minutes+' min', '每 '+minutes+' 分钟') : '06:05'
    const note = {
      cls: t('Backfill by publication date. Use as_of for the version received by a cutoff.','按发布日期补采。用 as_of 查看当时已收到的版本。'),
      nbs: t('Polling accelerates around scheduled releases.','预定发布前后 10 分钟内改为每 5 分钟采集。'),
      nbs_calendar: t('Planned release in Shanghai time. Use scheduled_day to select a date.','预定发布时间按北京时间展示。使用 scheduled_day 筛选日期。'),
      fomc_calendar: t('The last US meeting date does not specify a decision time.','采用美国会议结束日，不能推断决议发布时刻。')
    }[id] ?? t('Only the current feed is available for collection. Earlier versions depend on local history.','仅采集上游当前列表，历史版本取决于本地积累。')
    rows.push({id,group,interval:minutes,title:t(...spec.title),tags:[...spec.title,precision,'news_read news_catalog news_download',minutes?'news_poll_cron':'news_calendar_cron'].join(' '),
      scope:spec.history?t('Date backfill','可按日期回补'):minutes?t('Rolling feed','滚动更新'):t('Planned','预告'),
      access:free, note:cadence+' · '+precision+' · '+note, path:'news/'+id+'/YYYY/YYYYMMDD.jsonl',
      guide:minutes?'news/':'calendars/', filter:spec.history?'backfill':minutes?'rolling':'calendar',
      command:'finance-mcp news_read source='+id+' limit=5', example:'items'})
  }
  for (const [id, spec] of Object.entries(market)) {
    const btc = id.startsWith('binance')
    const frequency = {spot:t('Spot','快照'),'1d':t('Daily','日线'),'1m':t('1 min','分钟线')}[spec.frequency]
    const aliases = btc?'Binance 比特币 币安':id==='wti_daily'?'DataHub EIA 油价 oil':'Gold API 金价 黄金 白银 银价 gold silver'
    const note = {
      binance_daily:t('Official closed bars by Shanghai date. Query today separately with market_realtime.','单独下载官方北京时间日线。今日未收盘价格用 market_realtime。'),
      binance_1min:t('One complete UTC day contains 1,440 closed bars.','完整 UTC 日有 1,440 根已结束的分钟线。'),
      wti_daily:t('Use the observation date. A missing quote is not zero.','以实际报价日为准，缺少报价不能填零。'),
      metals_spot:t('Snapshots are collected every five minutes. Missed prices cannot be reconstructed.','每 5 分钟采样，只保留实际收到的报价。'),
      metals_daily:t('Gold and silver share ten hourly history attempts per workspace, including retries.','金银历史查询共用工作区每小时 10 次额度，重试也计入。')
    }[id]
    const symbol = spec.symbols[0]
    rows.push({id,group:'market',title:t(...spec.title),live:spec.live, tags:[aliases,...spec.title,...spec.symbols,spec.zone,'market_catalog market_read market_coverage',spec.live?'market_realtime':'',spec.frequency==='spot'?'market_spot_cron':'market_download'].join(' '),
      scope:frequency+' · '+(spec.zone==='Asia/Shanghai'?t('Shanghai','北京时间'):spec.zone==='observation date'?t('Quote date','报价日'):spec.zone),
      access:id==='metals_daily'?'GOLD_API_KEY':free,filter:spec.frequency,
      note:[spec.symbols.join(' / '),btc?'USDT':spec.unit,note].join(' · '),
      path:'market/'+id+'/'+symbol+'/'+(spec.frequency==='1d'?'YYYY.parquet':'YYYY/YYYYMMDD.parquet'),
      guide:btc?'klines/':'commodities/',command:'finance-mcp market_read dataset='+id+' symbol='+symbol+' limit=5',
      example:'rows · versions'})
  }
  for (const {id: number,name:id,group,market,path,endpoint,api,purpose,category} of entries) {
    const label = groups.find(g => g[0] === group)
    const kind = label ? t(label[1],label[0]) : t('On demand', '按参数请求')
    const scope = api.live ? t('Live','实时') : t('Historical','历史')
    const area = markets[market]
    const condition = category.replace('通用 · ', '')
    const title = labels[id] ?? area ?? [requests[condition],condition]
    const fields = api.params.slice(0,6).join(', ')
    const note = [
      number ? '' : t('No dedicated schedule. Supply parameters on request.','按参数请求，无专用定时任务。'),
      t('Provider API '+endpoint,purpose || '上游调用 '+endpoint), fields
    ].filter(Boolean).join(' · ')
    rows.push({id,group:'tushare',title:t(...title),scope:kind+' · '+scope,access:t('Account permissions','按账号权限'),
      tags:[endpoint,market,category,purpose,fields,'tushare_catalog tushare_read tushare_coverage',api.live?'tushare_realtime':'tushare_download',area?.join(' '),title.join(' '),scope,number,kind].join(' '),
      filter:api.live?'live':number?'dedicated':'general',market,live:api.live,dedicated:!!number,
      note, guide:'tushare/catalog/#api-'+id, path:path?'tushare/'+path:'',
      command:`finance-mcp tushare_catalog | python -c 'import json, sys
print(json.load(sys.stdin).get("${id}"))'`,
      example:t('Look up parameters for ','在目录中查找 ')+id})
  }
  if (new Set(rows.map(r=>r.id)).size!==rows.length) throw Error('Duplicate catalog ID')
  for (const row of rows) {
    if (!row.title || !row.note || !row.guide || !row.command || row.note.includes('undefined')) {
      throw Error('Incomplete public metadata for '+row.id)
    }
  }
  const byId = new Map(rows.map(row=>[row.id,row]))
  return [...featured.map(id=>byId.get(id)), ...rows.filter(row=>!featured.includes(row.id))]
}

export function records(t) {
  // Language switches keep the query, page and open record in the URL.
  const alternate = new Map(localizedRecords((en,zh)=>t(zh,en)).map(row=>[row.id,row]))
  return localizedRecords(t).map(row=>{
    const other = alternate.get(row.id)
    const terms = [row.tags,other.tags,other.title,other.scope,other.access]
    if (row.group==='tushare') terms.push(row.dedicated?'dedicated 专用':'general 通用')
    return {...row,tags:[...new Set(terms.join(' ').split(/\s+/))].join(' ')}
  })
}

export function explorer(page) {
  const {t,root,lang,catalog} = page
  const labels = categories(t)
  const home = !page.file
  const guide = root+'docs/'+lang+'/'
  return `<div class="explorer" data-catalog data-size="${home?6:12}">
    <div class="browse"><div class="groups">${Object.entries(labels).map(([id,name])=>
      `<button data-group="${id}" aria-pressed="${id==='all'}">${name} <small>${catalog.filter(r=>id==='all'||id===r.group).length}</small></button>`).join('')}</div>
      <label class="find">${icon('search')}<input type="search" autocomplete="off" aria-label="${t('Search datasets','搜索数据')}" placeholder="${t('BTC, gold, daily…','搜索 BTC、金价、daily…')}"><kbd>/</kbd></label>
    </div>
    <div class="refine" hidden><select aria-label="${t('Filter by type','按类型筛选')}"></select><select hidden aria-label="${t('Filter by market','按市场筛选')}"></select></div>
    <div class="record-head"><span>${t('Source','数据 · 来源')}</span><span>${t('Identifier','调用名称')}</span><span>${t('Coverage','数据范围')}</span><span>${t('Access','访问条件')}</span></div>
    <div class="records">${renderRecords(home?catalog.slice(0,6):catalog,t,guide)}</div>
    <div class="browse bottom"><output aria-live="polite">${catalog.length} ${t('entries','条目录记录')}</output>
      <div><button data-reset>${t('Reset','重置')}</button><button data-prev disabled>← ${t('Previous','上一页')}</button><button data-next disabled>${t('Next','下一页')} →</button></div></div>
    ${home?`<a class="more" data-all href="${guide}sources/">${escape(t('Open full catalog','打开完整目录'))} ${icon('arrow')}</a>`:''}
  </div>`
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
export function guideLinks(page) {
  const {key,catalog,t,root,lang} = page
  if (!related[key]) return page.article
  const links = related[key].map(id=>{
    const row = catalog.find(r=>r.id===id)
    if (!row) throw Error('Unknown guide dataset '+id)
    return `<a title="${escape(row.title+' · '+row.access)}" href="${root}docs/${lang}/sources/?group=${row.group}#${id}">${id} ${icon('next')}</a>`
  }).join('')
  return page.article.replace('</p>', `</p><div class="guide-links"><strong>${t('Look up','查接口')}</strong>${links}</div>`)
}
