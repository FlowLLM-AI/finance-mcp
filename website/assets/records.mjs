// Shared by static rendering and the browser. Only public metadata enters these templates.
export const categories = t => ({
  all:t('All','全部'), news:t('News','新闻'), calendar:t('Calendars','日历'),
  market:t('Markets','行情'), tushare:'Tushare'
})

const escape = text => text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')

export function matches(rows, {group='all',q='',type='',market=''}) {
  const words = q.toLowerCase().trim().split(/\s+/).filter(Boolean)
  const exact = q.toLowerCase().trim()
  const found = rows.filter(row => {
    if (group !== 'all' && group !== row.group || market && row.market !== market) return false
    const modes = {dedicated:row.dedicated, general:row.dedicated===false, live:row.live, history:row.live===false}
    if (type && !(Object.hasOwn(modes,type) ? modes[type] : row.filter===type)) return false
    const text = [row.id,row.title,row.scope,row.tags,row.access].join(' ').toLowerCase()
    return words.every(word => text.includes(word))
  })
  return found.sort((a,b) => Number(b.id===exact)-Number(a.id===exact))
}

export function renderRecords(rows,t,guide) {
  const names = categories(t)
  const copy = t('Copy','复制')
  if (!rows.length) return `<p class="no-match">${t('No matches. Try BTC or reset the filters.','没有匹配的数据。试试 BTC，或重置筛选。')}</p>`
  return rows.map(row => `<details id="${escape(row.id)}" class="record">
    <summary><strong><span class="source-mark ${row.group}" aria-label="${names[row.group]}">${{news:'≡',calendar:'▦',market:'↗',tushare:'T'}[row.group]}</span>${escape(row.title)}</strong>
    <span class="api-id">${escape(row.id)}</span><span>${escape(row.scope)}</span><span>${escape(row.access)}</span></summary>
    <div class="record-body">
      <p>${escape(row.note)}</p>
      ${row.path?`<div class="path">resource/${escape(row.path)}</div>`:''}
      <div class="code-block"><div class="code-head">${escape(row.example)}<button class="copy-code">${copy}</button></div>
      <pre><code>${escape(row.command)}</code></pre></div>
      <a href="${guide}${escape(row.guide)}">${t('Usage guide','查看使用指南')} →</a>
      <a href="${guide}sources/?group=${row.group}#${escape(row.id)}">${t('Permalink','固定链接')} ↗</a>
      ${row.cases ? `<div class="record-notes"><strong>${t('Field notes','使用经验')}</strong>${row.cases
        .map(c => `<a href="${guide}${escape(c.url)}">${escape(c.title)}</a>`).join('')}</div>` : ''}
    </div></details>`).join('')
}
