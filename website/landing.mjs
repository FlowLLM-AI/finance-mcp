import { codeBlock, escape, icon, repo } from './ui.mjs'

// A schematic price series for the illustration. No live quotes are displayed.
function plot() {
  const values = [143,132,141,121,114,119,99,81,94,90,112,107,81,84,67,61,46,58,75,74,55,60,43,27,35,19]
  const points = values.map((v,i) => `${i*20},${v}`).join(' ')
  return `<svg class="plot" viewBox="0 0 500 192" role="presentation">
    <defs>
      <linearGradient id="wash" x2="0" y2="1"><stop stop-color="#0fd5a1" stop-opacity=".28"/><stop offset="1" stop-color="#0fd5a1" stop-opacity="0"/></linearGradient>
      <pattern id="mesh" patternUnits="userSpaceOnUse" width="50" height="40"><path d="M0 40V0h50" fill="none" stroke="currentColor" opacity=".22"/></pattern>
    </defs>
    <rect width="500" height="192" fill="url(#mesh)"/>
    <polygon points="0,180 ${points} 500,180" fill="url(#wash)"/>
    ${values.map((v,i) => `<path d="M${i*20} 191v-${9+(v*17)%33}" stroke="currentColor" stroke-width="9" opacity=".23"/>`).join('')}
    <polyline points="${points}" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linejoin="round" pathLength="1"/>
    <circle cx="500" cy="19" r="11" fill="currentColor" opacity=".18"/><circle cx="500" cy="19" r="5" fill="currentColor"/>
  </svg>`
}

const series = (count, draw) => Array.from({ length: count }, (_, i) => draw(i)).join('')

function currents() {
  return `<svg class="currents" aria-hidden="true" viewBox="0 0 1600 800" preserveAspectRatio="none" fill="none">
    <defs>
      <linearGradient id="current">
        <stop stop-color="#0bc59f"/><stop offset=".28" stop-color="#1bcec8"/>
        <stop offset=".51" stop-color="#03c6e6"/><stop offset=".78" stop-color="#268cff"/>
        <stop offset="1" stop-color="#666cff"/>
      </linearGradient>
    </defs>
    <g stroke="url(#current)">
      ${series(46, i => {
        const n = i - 19
        return `<path d="M-10 ${538 + n * 5} C385 ${850 - n * 4} 660 ${711 + n * 6} 915 ${438 + n * 3}
          S1360 ${562 - n * 8} 1610 ${230 + n * 8}" opacity="${(.08 + .29 * Math.exp(-Math.abs(n)/7)).toFixed(2)}"/>`
      })}
      ${series(20, i => `<path stroke-dasharray="1 7" opacity=".24" d="M-10 ${600 + 7*i} Q450 ${839 - 7*i} 1000 ${437 + 4*i} T1610 ${136 + 10*i}"/>`)}
      <path class="current-spark" d="M-10 538C385 850 660 711 915 438S1360 562 1610 230" stroke-width="2.5" stroke-dasharray="7 370"/>
    </g>
  </svg>`
}

export function landing(page, peers, link) {
  const { t, version, python } = page
  const get = key => peers.find(p => p.key === key)
  const readme = get('readme')
  const { setup, start, run } = get('quickstart.md').examples
  const sources = [
    ['cls', `news_download 'sources=["cls"]'`],
    ['btc', `market_download 'datasets=["binance_1min"]'`],
  ]
  const { cli, mcp, http, sdk } = get('api.md').examples
  const labels = { cls: t('Cailian Press news', '财联社快讯'), btc: t('BTCUSDT one-minute candles', 'BTCUSDT 1 分钟 K 线') }
  const quick = link('quickstart.md')
  const more = (key,label) => `<a class="more" href="${link(key)}">${label} ${icon('arrow')}</a>`
  const routes = [
    ['cli', 'CLI', cli, 'sh'], ['mcp', 'MCP', mcp, 'python'],
    ['http', 'HTTP', http, 'sh'], ['sdk','Python SDK', sdk, 'python'],
  ]
  return `<main id="main">
    <section class="hero">
      ${currents()}
      <div class="wrap stage">
        <div class="intro">
          <a class="version" href="${quick}"><i></i>v${escape(version)} <b></b> Python ${escape(python)} ${icon('next')}</a>
          <h1>Finance <span>MCP</span></h1>
          <p>${escape(readme.tagline)}</p>
          <div class="actions">
            <a class="primary" href="${quick}">${t('Get started','快速开始')} ${icon('arrow')}</a>
            <a class="secondary" href="${repo}">${icon('github')} GitHub</a>
          </div>
          <div class="built">${t('Built with','基于')} <a href="https://flowllm-ai.github.io/flowllm/${t('','zh/')}">FlowLLM ${icon('external')}</a></div>
        </div>
        <div class="chart">
          <div class="chart-head"><span>${icon('file')} ${t('Collection jobs','采集任务')}</span><small>${t('Example data','示例数据')}</small></div>
          ${plot()}
          <div class="selection" role="group" aria-label="${t('Choose a dataset','选择数据集')}">
            ${sources.map(([connector],i) => `<button data-source="${escape(connector)}" aria-pressed="${!i}" title="${labels[connector]}">${escape(connector)}</button>`).join('')}
          </div>
          <div aria-live="polite">${sources.map(([connector,job],i) => `
            <div class="source-view" ${i?'hidden':''} data-view="${escape(connector)}">
              <strong>${escape(labels[connector])}</strong><small>${t('One local run','本地执行一次')}</small>
              ${codeBlock('finance-mcp start job=' + job, 'sh', t, '')}
            </div>`).join('')}</div>
        </div>
      </div>
      <a class="scroll" href="#examples" aria-label="${t('View examples','查看调用示例')}"><span></span></a>
    </section>
    <section id="examples" class="wrap section">
      <div class="eyebrow">${t('Interfaces','调用方式')}</div>
      <h2>${t('One job,','一个任务，')}<em>${t(' four interfaces','四种调用方式')}</em></h2>
      <p>${t('Starting the service in terminal A enables automatic downloads and may use provider quotas. Read up to five saved articles in terminal B. The SDK can read locally on its own.','终端 A 启动服务后会自动联网下载，并可能消耗账号额度。终端 B 读取最近 5 条已保存的快讯。SDK 可以独立读取本地文件。')}</p>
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
      ${more('api.md',t('See all four examples','查看四种接入方式'))}
    </section>
    <section class="soft"><div class="wrap section">
      <div class="eyebrow">${t('Data workflow','数据流程')}</div>
      <h2>${t('Work with local files','使用本地数据')}</h2>
      <div class="steps">${[
        [t('News','财联社快讯'),'news.md',t('Preview recent articles or resume from a saved position in JSONL.','查看最新快讯，或从 JSONL 上次读到的位置继续。')],
        [t('Candles','Binance 分钟线'),'klines.md',t('Read a full Shanghai day from two UTC Parquet files.','合并两个 UTC 日期的 Parquet 文件，读取北京时间的一整天。')],
        [t('Schedules','定时更新'),'configuration.md',t('Keep files up to date and grant access to selected jobs.','定时下载，按需开放任务给 Agent。')],
      ].map(([name,key,text],idx) => `<a href="${link(key)}"><div class="signal signal-${idx}" aria-hidden="true">${signal(idx)}</div><h3>${name} ${icon('arrow')}</h3><p>${text}</p></a>`).join('')}</div>
      ${more('contributing.md',t('Contribute datasets and notes','贡献数据和使用经验'))}
    </div></section>
    <section class="wrap section split last">
      <div><div class="eyebrow">${t('Quickstart','快速开始')}</div>
        <h2>${t('Start the local service','启动本机服务')}</h2>
        <p>${t('Keep terminal A running. In a new workspace, answer.items is empty until you download news.','保持终端 A 运行。新工作区还没有快讯，首次读取时 answer.items 为空。')}</p>
        ${more('quickstart.md',t('Options and examples','查看参数和示例'))}
        ${more('agents.md',t('Connect an agent','接入 Agent'))}
      </div>
      <div>${codeBlock(setup,'sh',t,t('Install','安装'))}${codeBlock(start,'sh',t,t('Terminal A · Start the service','终端 A · 启动服务'))}${codeBlock(run,'sh',t,t('Terminal B · Read saved news','终端 B · 读取本地快讯'))}</div>
    </section>
  </main>`
}

function signal(index) {
  const shapes = [
    '<path d="M8 10H82M8 26H56M8 42H73"/>',
    '<path d="M10 29V48M28 15V33M46 24V40M64 10V28M82 5V17" stroke-width="8"/><path d="M10 22V55M28 9V40M46 18V49M64 3V34M82 1V23" stroke-width="2"/>',
    '<circle cx="32" cy="29" r="22"/><path d="M32 14V29L43 35"/>',
  ]
  return `<svg viewBox="0 0 96 58" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round">${shapes[index]}</svg>`
}
