import { codeBlock, escape, icon } from '@flowllm-ai/docs'
import { cards } from './art.mjs'
import { explorer, timetable } from './sources.mjs'

function hero(page, link, tagline) {
  const {t, root, python, catalog} = page
  const caseCount = new Set(catalog.flatMap(row => row.cases?.map(item => item.url) ?? [])).size
  const mobile = cards(true)
  const areas = cards(false).map(({label,id,x,y,w,h,group},i)=>{
    if (!catalog.some(row=>row.id===id && row.group===group)) throw Error('Missing illustrated dataset '+id)
    return `<a class="area" aria-label="${label} · ${id}" title="${label} · ${id}"
      style="--x:${x/8}%;--w:${w/8}%;--mx:${mobile[i].x/8}%;--mw:${mobile[i].w/8}%;--y:${100*y/596}%;--h:${100*h/596}%;--my:${100*mobile[i].y/596}%;--mh:${100*mobile[i].h/596}%"
      href="${link('sources.md')}?group=${group}#${id}"></a>`
  }).join('')
  return `<section class="hero"><div class="wrap">
    <div class="headline">
      <a class="repo-link" href="${page.repo}"><i></i>GitHub<span></span>Python ${python} ${icon('next')}</a>
      <h1>Finance <span>MCP</span></h1>
      <p class="tagline">${escape(tagline)}</p>
      <p class="lede">${t('Browse ','从 ')}<a href="#data">${catalog.length} ${t('catalog entries','项数据与接口')}</a>${t(' for news, calendars and prices. Replay what your agent could see at the time. Explore ','中查找快讯、日历和行情。回放 Agent 当时收到的快讯，或查阅 ')}<a href="${link('tushare/pitfalls.md')}">${caseCount} ${t('Tushare cases (Chinese)','个 Tushare 避坑案例')}</a>${t(' on symbol changes, gaps and unusual volumes.', '，核对历史代码、缺失行情和异常成交量。')}</p>
      <div class="actions">
        <a class="primary" href="#start">${icon('cli')} ${t('Get started','快速开始')}</a>
        <a class="more" href="#replay">${t('Replay a headline','回放一条快讯')} ${icon('arrow')}</a>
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
        <p>${t('A full UTC day has 1,440 closed minutes. Check coverage first. For manual downloads, save operations.yaml as described in the download guide.','完整 UTC 日有 1,440 根已收盘分钟线。先查覆盖。若需手动补采，请按下载指南准备 operations.yaml。')}</p>
        <a class="more" href="${link('downloads.md')}">${t('Check and repair gaps','查看缺口与补采步骤')} ${icon('arrow')}</a>
      </div>
      ${codeBlock('finance-mcp market_coverage dataset=binance_1min symbol=BTCUSDT start=2026-12-15 end=2026-12-16','sh',t,t('01 / Check a saved day','01 / 检查本地分区'))}
      ${codeBlock(`finance-mcp run config=operations.yaml market_download 'datasets=["binance_1min"]' start=2026-12-15 end=2026-12-16`,'sh',t,t('02 / Optional network download','02 / 按需联网补采'))}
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
      t('One duplicate can hide a missing timestamp. Check the expected session times for each Shanghai or Shenzhen stock.','重复一条记录刚好能抵消一个缺口。检查沪深分钟线时，要逐只股票、逐个交易日核对每个时间点。')]
  ]
  return `<section class="wrap section" id="skill">
    <div class="eyebrow">Agent Skill</div>
    <h2>${t('From a question to ', '让 Agent ')}<em>${t('the right command','选对调用方式')}</em></h2>
    <p>${t('Use the CLI examples in SKILL.md or call the same job over MCP. Pick a question to see how to check the result.','SKILL.md 提供 CLI 调用示例和 MCP 参数对照。选一个问题，看看如何核对返回的数据。')}</p>
    <div class="lessons">
      <div>${notes.map(([id,,,question,answer],i)=>`<button data-route="${id}" aria-pressed="${!i}">
        <small>${id}_read</small><b>${question}</b><span>${answer}</span></button>`).join('')}</div>
      ${notes.map(([id,image,guide,title],i)=>`<div class="note" data-panel="${id}" ${i?'hidden':''}>
        <img loading="lazy" src="${root}figure/${image}.svg" alt="${title}">
        <a class="more" href="${link(guide)}">${t('Check the data','查看数据核对方法')} ${icon('arrow')}</a></div>`).join('')}
    </div>
    <div class="skill-links">
      <a href="${link('agents.md')}">${icon('file')} ${t('Install a Skill','安装 Skill')} ${icon('arrow')}</a>
      <a href="${link('field-notes.md')}">${t('Read field notes','查看数据使用经验')} ${icon('arrow')}</a>
      <a href="${link('contributing.md')}">${t('Contribute a field note','贡献避坑经验')} ${icon('arrow')}</a>
    </div>
  </section>`
}

function replay(t, link) {
  const examples = [
    ['10:02','insufficient_history',t('The archive has no receipts yet.','当前来源还没有接收记录。')],
    ['10:05','Original',t('Only the first version has arrived.','此时只收到原稿。')],
    ['10:10','Correction',t('The correction replaces the first version in this snapshot.','本次快照里，更正稿已经替代原稿。')]
  ]
  return `<section id="replay" class="wrap section">
    <div>
      <div class="eyebrow">${t('Why Finance MCP?', '为什么用 Finance MCP？')} · ${t('Offline replay', '离线回放')} · UTC+8</div>
      <h2>${t('What could an agent see at ','Agent 在 ')}<em data-cutoff>10:05</em>${t('?',' 能看到什么？')}</h2>
      <p>${t('A CLS headline was published at 10:00. The archive received it at 10:03 and a correction at 10:09. Choose a cutoff to replay this simulated story.','财联社快讯 10:00 发布，存档 10:03 收到原稿、10:09 收到更正。选择截止时刻，回放这条模拟消息。')}</p>
      <a class="more" href="${link('replay.md')}">${t('Run the experiment','运行离线实验')} ${icon('arrow')}</a>
      <a class="more" href="${link('lifecycle.md')}">${t('How it works','工作原理')} ${icon('arrow')}</a>
    </div>
    <div class="replay-control">
      <div class="routes" role="group" aria-label="${t('Select a cutoff','选择截止时刻')}">
        ${examples.map(([stamp],i)=>`<button data-route="cut-${i}" aria-pressed="${i===1}">${stamp}</button>`).join('')}
      </div>
      <div aria-live="polite">
        ${examples.map(([stamp,answer,reason],i)=>`<div data-panel="cut-${i}" ${i===1?'':'hidden'}>
          <strong>${answer}</strong><p>${reason}</p>
          ${codeBlock(`finance-mcp news_read source=cls as_of=2026-12-15T${stamp}:00+08:00`,'sh',t,t('On your own archive','查询自己的存档'))}
        </div>`).join('')}
      </div>
    </div>
  </section>`
}

export function landing(page, site, link) {
  const { t, catalog } = page
  const get = key => site.pages.get(key)
  const { setup, source, start, run, snapshot, response } = get('quickstart.md').examples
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
      ${codeBlock(`finance-mcp start schedules.${job.id}.enabled=false`,'sh',t,t('Start without this schedule','启动服务并禁用该定时任务'))}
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
    ${hero(page, link, get('readme').tagline)}
    ${replay(t,link)}
    <section class="wrap section" id="start">
      <div class="eyebrow">${t('Quick start', '快速开始')}</div><h2>${t('Start with the catalog','先查目录，再读数据')}</h2>
      <p>${t('Choose PyPI or source on Linux or macOS with Python 3.11+. Use two terminals in the same environment. The default service runs 19 schedules, contacts providers and may use your account quota.','在 Linux 或 macOS 上选择 PyPI 或源码安装。两个终端使用同一个 Python 3.11+ 环境。默认服务会启动 19 个定时任务，联网下载并可能消耗账号额度。')}</p>
      <div class="install">
        <div class="routes" role="group" aria-label="${t('Installation method','安装方式')}">
          <button data-route="pip" aria-pressed="true">PyPI</button>
          <button data-route="git" aria-pressed="false">${t('From source','从源码安装')}</button>
        </div>
        <div data-panel="pip">${codeBlock(setup,'sh',t,'01 · PyPI')}</div>
        <div data-panel="git" hidden>${codeBlock(source,'sh',t,t('01 · From source','01 · 源码安装'))}</div>
      </div>
      <div class="steps">${[start,run,snapshot].map((command,i)=>codeBlock(command,'sh',t,[
        t('02 · Terminal A · Keep running','02 · 终端 A 保持运行'),t('03 · Terminal B · List sources','03 · 终端 B 查目录'),t('04 · Terminal B · Read headlines','04 · 终端 B 读快讯')][i])).join('')}</div>
      <p>${t('Run finance-mcp health_check and look for ready = true. A healthy service can still return an empty list before the first download. Check answer.cls.last_success for the latest successful poll.','执行 finance-mcp health_check，确认 ready = true。服务就绪时可能尚无快讯，查看目录里的 answer.cls.last_success 可了解上次成功采集的时间。')}</p>
      ${more('quickstart.md',get('quickstart.md').title)}
      ${more('troubleshooting.md',get('troubleshooting.md').title)}
      <details id="examples">
        <summary>${t('Read saved articles via CLI, MCP, HTTP or Python','通过 CLI、MCP、HTTP 或 Python 读取快讯')}</summary>
      <div class="routes" role="group" aria-label="${t('Interface','调用方式')}">
        ${routes.map(([id,label],i) => `<button data-route="${id}" aria-pressed="${!i}">${icon(id)}${label}</button>`).join('')}
      </div>
      <div class="samples">
        <p>${t('For CLI, MCP and HTTP, reuse the service in terminal A. The Python SDK runs locally.','CLI、MCP、HTTP 复用终端 A 的服务。Python SDK 直接在本地运行。')}</p>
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
      <p>${t('When finished, stop the service you started from the original working directory.','体验结束后，在原启动目录停止自己启动的服务。')}</p>
      ${codeBlock('finance-mcp daemon stop','sh',t,t('Terminal B · Stop the service','终端 B · 停止服务'))}
    </section>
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
    <div class="wrap footer-links">${['architecture.md','tools.md','contributing.md'].map(key=>more(key,get(key).title)).join('')}</div>
  </main>`
}
