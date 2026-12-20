import { codeBlock, escape, icon, repo } from './ui.mjs'
import { cards } from './art.mjs'
import { explorer, timetable } from './sources.mjs'

const note = name => repo+'/blob/main/finance_mcp/builtin/skills/finance-mcp/references/'+name+'.md'

function hero(page, link) {
  const {t, root, version, python, catalog} = page
  const mobile = cards(true)
  const areas = cards(false).map(({label,id,x,y,w,h,group},i)=>{
    if (!catalog.some(row=>row.id===id && row.group===group)) throw Error('Missing illustrated dataset '+id)
    return `<a class="area" aria-label="${label} · ${id}" title="${label} · ${id}"
      style="--x:${x/8}%;--w:${w/8}%;--mx:${mobile[i].x/8}%;--mw:${mobile[i].w/8}%;top:${100*y/596}%;height:${100*h/596}%"
      href="${link('sources.md')}?group=${group}#${id}"></a>`
  }).join('')
  return `<section class="hero"><div class="wrap">
    <div class="headline">
      <a class="version" href="${repo}"><i></i>v${version}<span></span>Python ${python} ${icon('next')}</a>
      <h1>Finance <span>MCP</span></h1>
      <p class="tagline">${t('One place for your agent’s financial data.','面向 AI Agent 的<br>一站式金融数据服务。')}</p>
      <p class="lede">${t(`Explore ${catalog.length} entries across markets, macro data and news. Schedule downloads, check for gaps and use the bundled Skill to catch common mistakes.`,`从股票、ETF 到比特币、金银和财经快讯，收录 ${catalog.length} 项数据与接口。支持定时下载、补缺和版本核对，附带数据避坑 Skill。`)}</p>
      <div class="actions">
        <a href="#data">${t('Explore data','浏览数据目录')} ${icon('arrow')}</a>
        <a href="#start">${icon('cli')} ${t('Get started','快速开始')}</a>
      </div>
    </div>
    <div class="flow">
      <picture>
        <source media="(max-width:540px)" srcset="${root}figure/finance-flow-compact.svg">
        <img width="800" height="596" src="${root}figure/finance-mcp-animated.svg" alt="${t('Stocks, ETFs, indices, macro data, crypto, commodities, news and calendars flow into local storage.','证券、宏观、加密货币、商品、新闻与日历汇入本地数据仓。')}">
      </picture>
      ${areas}
      <button id="motion" aria-pressed="false">${t('Pause animation','暂停动画')}</button>
    </div>
  </div></section>`
}

function downloads(page,link) {
  const {t} = page
  const items = [
    ['clock','tushare/schedule.md',t('Schedule by market','按市场更新'),
      t('Follow trading days and market hours. The US schedule adjusts for daylight saving time.','沪深、港股、美股分别按交易日安排任务，美股采集时点随夏令时调整。')],
    ['sliders','tushare/limits.md',t('Share rate limits','共享请求额度'),
      t('Manual and scheduled Tushare requests share a rate limit for the same account and workspace.','同一工作区、同一账号的手动下载和定时任务共用 Tushare 限速，避免各自重复消耗额度。')],
    ['reset','workspace.md',t('Resume interrupted work','中断后接着补'),
      t('Reuse completed Tushare minute batches on retry. BTC records missing windows for later repair.','Tushare 分钟线重试时复用已完成的小批次。BTC 把缺失区间记下来，后续继续补采。')],
    ['check','tushare/storage.md',t('Verify before use','检查分区与版本'),
      t('Check mainland stock minutes by symbol and session. Save the partition revision to reproduce a read while the version is retained.','按证券和交易日检查沪深分钟覆盖。记录分区版本号，在保留期内可复查同一版数据。')]
  ]
  return `<section class="management" id="downloads"><div class="wrap section">
    <div class="eyebrow">Download management</div>
    <h2>${t('Keep local data current.','持续更新，')} <em>${t('Catch missing data.','缺了知道怎么补。')}</em></h2>
    <div class="features">${items.map(([key,href,title,description])=>`<a href="${link(href)}">
      ${icon(key)}<h3>${title} ${icon('next')}</h3><p>${description}</p></a>`).join('')}</div>
    <div class="runbook">
      <div><div class="eyebrow">BTCUSDT / 1 min</div>
        <h3>${t('Is this day complete?', '这一天的分钟线齐了吗？')}</h3>
        <p>${t('A full UTC day has 1,440 closed minutes. Check coverage, retry the affected date in the same workspace, then run the check again.','完整 UTC 日有 1,440 根已收盘分钟线。先查覆盖，发现缺口再在同一工作区补采当天，最后复查。')}</p>
        <a class="more" href="${link('klines.md')}">${t('Read the BTC guide','查看 BTC 校验规则')} ${icon('arrow')}</a>
      </div>
      ${codeBlock('finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16','sh',t,t('01 / Check a saved day','01 / 检查本地分区'))}
      ${codeBlock(`finance-mcp start job=market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16`,'sh',t,t('02 / Optional network download','02 / 按需联网补采'))}
    </div>
  </div></section>`
}

function fieldNotes(page,link) {
  const {t,root} = page
  const notes = [
    ['news','news-history','news.md',t('Was the correction visible at 10:05?','10:05 的回测能读到修订稿吗？'),
      t('The first version arrived at 10:03. The correction arrived at 10:09. Use as_of to keep the first version.','10:03 收到原稿，10:09 才收到更正。用 as_of 截到 10:05，回测只能读到原稿。')],
    ['market','utc-day','klines.md',t('Why read two files for one day?','为什么一天要读两个文件？'),
      t('Binance minute files roll over at 08:00 Shanghai time. A local day spans two UTC files.','BTC 分钟线按 UTC 日存储，北京时间 08:00 换文件。还原一个北京时间自然日要跨两个分区。')],
    ['tushare','coverage','tushare/stocks.md',t('Can the row count hide a gap?','行数对了，为什么还缺一分钟？'),
      t('One duplicate can hide a missing timestamp. Check each mainland stock against its expected session times.','重复一条记录刚好能抵消一个缺口。检查沪深分钟线时，要逐只股票、逐个交易日核对每个时间点。')]
  ]
  return `<section class="wrap section" id="skill">
    <div class="eyebrow">Agent Skill / Field notes</div>
    <h2>${t('Teach your agent ', '把数据里的坑，')}<em>${t('what to check.', '写进 Skill。')}</em></h2>
    <p>${t('The bundled Skill pairs commands with field notes on real data. Select a question to explore the evidence.','内置 Skill 把命令和真实数据的使用经验放在一起。选一个问题，看看 Agent 该如何判断。')}</p>
    <div class="lessons">
      <div>${notes.map(([id,,,question,answer],i)=>`<button data-route="${id}" aria-pressed="${!i}">
        <small>references/${id}.md</small><b>${question}</b><span>${answer}</span></button>`).join('')}</div>
      ${notes.map(([id,image,guide,title],i)=>`<div class="note" data-panel="${id}" ${i?'hidden':''}>
        <img loading="lazy" src="${root}figure/${image}.svg" alt="${title}">
        <a class="more" href="${note(id)}">${t('Read field notes (Chinese)','阅读原始避坑笔记')} ${icon('external')}</a>
        <a class="more" href="${link(guide)}">${t('Usage guide','查看操作指南')} ${icon('arrow')}</a></div>`).join('')}
    </div>
    <div class="skill-links">
      <a href="${link('field-notes.md')}">${icon('file')} ${t('Explore the bundled Skill','查看数据避坑 Skill')} ${icon('arrow')}</a>
      <a href="${link('agents.md')}">${t('Generate a command guide for your role','按权限生成调用指南')} ${icon('arrow')}</a>
      <a href="${link('contributing.md')}">${t('Contribute a field note','贡献避坑经验')} ${icon('arrow')}</a>
    </div>
  </section>`
}

export function landing(page, peers, link) {
  const { t, catalog } = page
  const get = key => peers.find(p => p.key === key)
  const { setup, start, run, response } = get('quickstart.md').examples
  const { cli, mcp, http, sdk } = get('api.md').examples
  const more = (key,label) => `<a class="more" href="${link(key)}">${label} ${icon('arrow')}</a>`
  const routes = [
    ['cli', 'CLI', cli, 'sh'], ['mcp', 'MCP', mcp, 'python'],
    ['http', 'HTTP', http, 'sh'], ['sdk','Python SDK', sdk, 'python'],
  ]
  const jobs = timetable(t)
  const slots = jobs.flatMap(job => job.times.map(time => ({job,time}))).sort((a,b)=>a.time.localeCompare(b.time))
  const dataLink = row => `<a href="${link('sources.md')}?group=${row.group}#${row.id}">${escape(row.title)}</a>`
  function jobDetail(job,when) {
    const targets = job.targets.map(id=>page.catalog.find(row=>row.id===id))
    return `<details><summary><b>${when}</b> ${job.label}</summary>
      <code>${job.id}</code>
      <p>${targets.map(dataLink).join(' · ')}</p>
      ${codeBlock('finance-mcp start jobs.'+job.id+'.enabled=false','sh',t,t('Disable at startup','启动时关闭此项'))}
      ${more('configuration.md',get('configuration.md').title)}</details>`
  }
  const count = key => catalog.filter(row=>row.group===key).length
  const dedicated = catalog.filter(row=>row.dedicated).length
  const metrics = [
    [count('tushare'),'Tushare '+t('APIs','接口'),'tushare/overview.md'],
    [count('market'),t('Price datasets','行情数据集'),'klines.md'],
    [count('news'),t('News feeds','新闻源'),'news.md'],
    [count('calendar'),t('Calendars','发布日历'),'calendars.md']
  ]
  return `<main id="main">
    ${hero(page,link)}
    <section class="wrap section" id="data">
      <div class="eyebrow">Data catalog</div>
      <h2>${t('Explore ', '一站查找 ')}<em>${catalog.length} ${t('catalog entries','项金融数据')}</em></h2>
      <div class="metrics">${metrics.map(([n,label,guide])=>`<a href="${link(guide)}"><b>${n}</b> ${label} ${icon('next')}</a>`).join('')}</div>
      <p>${t(`Tushare includes ${dedicated} APIs with dedicated collection rules and ${count('tushare')-dedicated} on-demand APIs. Access depends on your account.`,`Tushare 中有 ${dedicated} 项配有专用采集规则，另 ${count('tushare')-dedicated} 项按参数请求。实际访问范围取决于账号权限。`)}</p>
      ${explorer(page)}
    </section>
    ${downloads(page,link)}
    <section class="wrap section" id="schedule">
      <div class="eyebrow">Asia/Shanghai</div><h2>${t('19 schedules, from minutes to market close','19 个定时任务，按市场节奏更新。')}</h2>
      <p>${t('Six news and market jobs also run at startup. The 13 Tushare jobs follow their own market schedules.','新闻与行情的 6 个任务启动时也会运行。Tushare 的 13 个任务按各市场时间表执行。')}</p>
      <div class="schedule">
        <div class="routes">
          <button data-route="time" aria-pressed="true">${t('By time','按时间')}</button>
          <button data-route="source" aria-pressed="false">${t('By dataset','按数据')}</button>
        </div>
        <div data-panel="time">
          <div class="jobs">${jobs.filter(job=>!job.times.length).map(job=>jobDetail(job,job.cadence)).join('')}</div>
          <div class="slots">${slots.map(({job,time})=>jobDetail(job,time)).join('')}</div>
        </div>
        <div class="cadence" data-panel="source" hidden>
          ${page.catalog.filter(row=>row.group!=='tushare').map(row=>
            `<div>${dataLink(row)}<span>${jobs.filter(job=>job.targets.includes(row.id)).map(job=>
              row.interval ? t('Every '+row.interval+' min','每 '+row.interval+' 分钟') :
              job.id==='market_check_cron' ? job.cadence+t(' check',' 校验') :
              job.id==='market_daily_cron' && row.id!=='binance_daily' ? job.times.slice(1).join(' · ') : job.cadence
            ).join(' / ')}</span></div>`).join('')}
        </div>
      </div>
      ${['downloads.md','tushare/schedule.md','workspace.md','maintenance.md'].map(key=>more(key,get(key).title)).join('')}
    </section>
    ${fieldNotes(page,link)}
    <section class="wrap section" id="start">
      <div class="eyebrow">Quickstart</div><h2>${t('Start with the catalog','先查目录，再读数据')}</h2>
      <p>${t('Run in the repository root. All 19 schedules are on by default. Starting the service downloads data and may consume account quotas.','在仓库根目录运行。默认开启 19 个定时任务，启动服务会联网下载并可能消耗账号额度。')}</p>
      <div class="steps">${[setup,start,run].map((source,i)=>codeBlock(source,'sh',t,[
        t('01 · Install from source','01 · 源码安装'),t('02 · Terminal A · Keep running','02 · 终端 A 保持运行'),t('03 · Terminal B · List sources','03 · 终端 B 查目录')][i])).join('')}</div>
      <p>${t('Look for answer.cls.history in the result. A new workspace can list sources before any articles arrive.','结果中可查看 answer.cls.history。即使还没收到快讯，也能看到已获授权的来源。')}</p>
      ${more('quickstart.md',get('quickstart.md').title)}
      <details id="examples">
        <summary>${t('Read saved articles via CLI, MCP, HTTP or Python','通过 CLI、MCP、HTTP 或 Python 读取快讯')}</summary>
      <div class="routes" role="group" aria-label="${t('Interface','调用方式')}">
        ${routes.map(([id,label],i) => `<button data-route="${id}" aria-pressed="${!i}">${icon(id)}${label}</button>`).join('')}
      </div>
      <div class="samples">
        ${codeBlock(start,'sh',t,t('Terminal A · CLI, MCP and HTTP','终端 A · CLI、MCP 和 HTTP'))}
        <div aria-live="polite">
          ${routes.map(([id, label, code, lang],i) => `<div data-panel="${id}" ${i?'hidden':''}>
            ${codeBlock(code,lang,t,id === 'sdk' ? label : t('Terminal B · ','终端 B · ') + label)}
            <p>${id === 'sdk' ? t('Run in process without a service or token.','SDK 在当前进程运行，无需服务和令牌。') : t('Local access needs no token by default. Authenticated calls require a Bearer token.','本机默认无需令牌。开启鉴权后需提供 Bearer 令牌。')}</p>
          </div>`).join('')}
        </div>
      </div>
      <details class="answer"><summary>${t('Example response in a new workspace','新工作区返回示例')}</summary>${codeBlock(response,'json',t)}</details>
      ${more('api.md',t('See all four examples','查看四种接入方式'))}
      </details>
    </section>
    <div class="wrap footer-links">${['architecture.md','tools.md','contributing.md'].map(key=>more(key,get(key).title)).join('')}</div>
  </main>`
}
