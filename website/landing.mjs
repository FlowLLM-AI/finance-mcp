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

export function landing(page, peers, link) {
  const { t, version, python } = page
  const get = key => peers.find(p => p.key === key)
  const readme = get('readme')
  const [setup, run, example] = get('quickstart.md').snippets
  const { answer } = JSON.parse(example)
  const [start, cli, mcp, http, sdk, skill] = get('agents.md').snippets
  const labels = { cls: t('Cailian Press news', '财联社快讯'), daily: t('A-share daily prices', 'A 股日行情'), gold: t('Gold prices', '黄金日行情'), btc: t('BTCUSDT hourly candles', 'BTCUSDT 小时 K 线') }
  const quick = link('quickstart.md')
  const more = (key,label) => `<a class="more" href="${link(key)}">${label} ${icon('arrow')}</a>`
  const routes = [
    ['cli', 'CLI', cli, 'sh'], ['mcp', 'MCP', mcp, 'python'],
    ['http', 'HTTP', http, 'sh'], ['sdk','Python SDK', sdk, 'python'],
  ]
  return `<main id="main">
    <section class="hero"><div class="wrap split">
      <div class="intro">
        <a class="version" href="${link('development.md')}"><i></i>v${escape(version)} <b></b> Python ${escape(python)} ${icon('next')}</a>
        <h1>Finance <span>MCP</span></h1>
        <p>${escape(readme.tagline)}</p>
        <div class="actions">
          <a class="primary" href="${quick}">${t('Get started','快速开始')} ${icon('arrow')}</a>
          <a class="secondary" href="${repo}">${icon('github')} GitHub</a>
        </div>
        <div class="built">${t('Built with','基于')} <a href="https://flowllm-ai.github.io/flowllm/${t('','zh/')}">FlowLLM ${icon('external')}</a></div>
      </div>
      <div class="chart">
        <div class="chart-head"><span>${icon('file')} data_list</span><small>${t('Example data','示例数据')}</small></div>
        ${plot()}
        <div class="selection" role="group" aria-label="${t('Choose a dataset','选择数据集')}">
          ${answer.map(({connector},i) => `<button data-source="${escape(connector)}" aria-pressed="${!i}" title="${labels[connector]}">${escape(connector)}</button>`).join('')}
        </div>
        <div aria-live="polite">${answer.map(({connector,provider,dataset},i) => `
          <div class="source-view" ${i?'hidden':''} data-view="${escape(connector)}">
            <strong>${escape(labels[connector])}</strong><small>${escape(provider)} / ${escape(dataset)}</small>
            ${codeBlock('finance-mcp data_list connector=' + connector, 'sh', t, '')}
          </div>`).join('')}</div>
      </div>
    </div></section>
    <section id="examples" class="wrap section">
      <div class="eyebrow">${t('Interfaces','调用方式')}</div>
      <h2>${t('One catalog, four interfaces','四种入口，同一份数据目录')}</h2>
      <p>${t('List the datasets and see which ones have usage notes.','列出可查询的数据集，查看哪些来源提供了使用经验。')}</p>
      <div class="routes" role="group" aria-label="${t('Interface','调用方式')}">
        ${routes.map(([id,label],i) => `<button data-route="${id}" aria-pressed="${!i}">${icon(id)}${label}</button>`).join('')}
      </div>
      <div class="samples"><div aria-live="polite">
        ${routes.map(([id, label, code, lang],i) => `<div data-panel="${id}" ${i?'hidden':''}>
          ${codeBlock(code,lang,t,label)}
          <p>${id === 'sdk' ? t('The SDK reads the workspace in your Python process.','SDK 在当前 Python 进程内读取工作区。') : t('Start the service in another terminal with','先在另一个终端启动服务')} ${id==='sdk'?'':`<code>${escape(start)}</code>`}</p>
        </div>`).join('')}
      </div>
      ${codeBlock(JSON.stringify(answer,null,2),'json',t,t('Result · answer','查询结果 · answer'))}</div>
      ${more('agents.md',t('Connect an agent','接入 Agent'))}
    </section>
    <section class="soft"><div class="wrap section">
      <div class="eyebrow">${t('Data workflow','数据流程')}</div>
      <h2>${t('Trace a record back to its source','从一条记录追溯数据来源')}</h2>
      <div class="steps">${[
        ['data_notes','experience.md',t('Read provider notes and check how to interpret the dataset.','先读数据源使用经验，了解字段含义和适用范围。')],
        ['data_list','collection.md',t('Compare saved revisions and check which dates are covered.','查看已保存的版本，核对历史回补和增量更新的覆盖区间。')],
        ['data_read','tools.md',t('Use the full version key to read the exact copy behind a result.','传入完整版本键，重新读取分析时用的那份数据。')],
      ].map(([name,key,text],idx) => `<a href="${link(key)}"><b>0${idx+1}</b><h3>${name} ${icon('arrow')}</h3><p>${text}</p></a>`).join('')}</div>
      ${more('contributing.md',t('Contribute datasets and notes','贡献数据和使用经验'))}
    </div></section>
    <section class="wrap section split last">
      <div><div class="eyebrow">${t('Quickstart','快速开始')}</div>
        <h2>${t('Explore the catalog locally','在本地查看数据目录')}</h2>
        <p>${t('Install from source on Linux or macOS. Generate an agent guide from the same configuration.','在 Linux 或 macOS 上从源码安装。用同一份配置生成 Agent 使用指南。')}</p>
        ${more('configuration.md',t('Configure sources and access','配置来源与访问权限'))}
      </div>
      <div>${codeBlock(setup,'sh',t,t('Install','安装'))}${codeBlock(run,'sh',t,t('List datasets','列出数据集'))}${codeBlock(skill,'sh',t,'SKILL.md')}</div>
    </section>
  </main>`
}
