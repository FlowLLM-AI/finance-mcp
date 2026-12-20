// Shared by the static SVG renderer and the interactive schedule.
const range = (start, end, step = 60) => Array.from({length: (end - start) / step + 1}, (_, i) => start + i * step)
export const clock = n => [Math.floor(n / 60), n % 60].map(v => String(v).padStart(2, '0')).join(':')

export function schedule(open = true, winter = true) {
  const close = winter ? 300 : 240
  const pre = winter ? 1165 : 1105
  const post = open ? range(960, 1320) : []
  const reference = [480, 540, open ? 550 : 566, ...range(960, 1320)]
  const auction = open ? [...range(566, 569, 1), ...post] : []
  const minutes = open ? [...range(570, 690, 1), ...range(781, 900, 1), 905] : []
  return [
    ['全球指数', 'Global indices', range(0, 1320, 120).filter(t => !open || t < 560 || t > 900)],
    ['美股日表', 'US daily', open ? [...range(close, 540), 910] : range(close, close + 360)],
    ['美股财务', 'US financials', [915]],
    ['美股整表', 'US reference', range(pre, pre + 180)],
    ['港股整表', 'HK reference', [385, 445, 505, open ? 555 : 565]],
    ['港股盘后日表', 'HK daily', range(1020, 1320)],
    ['港股财务', 'HK financials', [1320]],
    ['境内整表', 'CN reference', reference],
    ['月末权重', 'Index weights', reference],
    ['盘前与盘后观察', 'Observations', reference],
    ['融资融券明细', 'Margin details', open ? [515, 545, ...post] : []],
    ['A 股盘前当日', 'Stock premarket', open ? [...range(540, 565, 5), ...post] : []],
    ['A 股集合竞价', 'Stock auction', auction],
    ['股票实时行情', 'Stock live', minutes],
    ['A 股盘后日表', 'Stocks daily', post],
    ['A 股历史分钟线', 'Stock minutes', open ? [1230] : []],
    ['ETF 集合竞价', 'ETF auction', auction],
    ['ETF 实时行情', 'ETF live', minutes],
    ['ETF 盘后日表', 'ETF daily', post],
    ['ETF 历史分钟线', 'ETF minutes', open ? [1230] : []]
  ]
}

export function marketForGroup(i) {
  return i === 0 ? 'global' : i < 4 ? 'us' : i < 7 ? 'hk' : i < 10 ? 'cn' : i < 16 ? 'stock' : 'etf'
}

// Combine consecutive minutes in live feeds, keeping the final snapshot separate.
function intervals(points) {
  const spans = []
  for (const t of points) {
    const last = spans.at(-1)
    if (points.length > 200 && last && last[1] + 1 === t) last[1] = t
    else spans.push([t,t])
  }
  return spans.map(([start,end]) => ({
    start, end, label: start === end ? clock(start) : clock(start) + '–' + clock(end)
  }))
}

export const dayPosition = minutes => minutes / 1440 * 100 + '%'

// Position the marks relative to a full day so the labels can stay at reading size.
export function track(points) {
  return intervals(points).map(({start,end,label}) => {
    const width = end > start ? `;width:${dayPosition(end-start)}` : ''
    return `<i${width ? ' class="ts-range"' : ''} data-time="${label}" style="left:${dayPosition(start)}${width}"></i>`
  }).join('')
}

export function timeLabel(points, zh) {
  if (!points.length) return zh ? '休市' : 'Closed'
  return intervals(points).map(span => span.label).join(' · ')
}

export function chart(zh, open = true, winter = true, selected = '') {
  const x = t => 184 + t * 0.49
  const title = zh ? '北京时间  ·  常规交易日' : 'BEIJING TIME  ·  REGULAR SESSIONS'
  const colors = {global:'#a45209',us:'#355cbf',hk:'#8970bc',cn:'#008275',stock:'#3267a4',etf:'#a05278'}
  const label = zh ? '盘中保护' : 'Protected'
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 916 673" role="img" aria-label="${title}" font-family="system-ui,sans-serif" fill="#283952">
    <rect width="916" height="673" rx="16" fill="#f7f9fc"/>
    <text x="20" y="31" font-weight="650" font-size="14">${title}</text>
    ${open ? `<rect x="${x(560)}" y="42" width="171.5" height="619" rx="7" fill="#e5f3f2"/><text x="${x(735)}" y="31" font-size="14" text-anchor="middle" fill="#007567">${label}</text>` : ''}
    ${range(0,1440,180).map(t=>`<path d="M${x(t)} 69v589" stroke="#dce4ec"/><text x="${x(t)}" y="59" text-anchor="middle" font-size="14">${clock(t)}</text>`).join('')}
    ${schedule(open,winter).map(([name,en,points],i) => {
      const color = colors[marketForGroup(i)]
      const active = !selected || points.some(t => clock(t) === selected)
      const marks = points.length > 200
        ? `<path d="M${x(570)} 0H${x(690)}M${x(781)} 0H${x(900)}" stroke="${color}" stroke-width="8" stroke-linecap="round"/><circle cx="${x(905)}" r="3"/>`
        : points.map(t=>`<circle cx="${x(t)}" r="4.5"/>`).join('')
      return `<g transform="translate(0 ${86+i*29})" opacity="${active ? 1 : .24}">
        <path d="M184 0H890" stroke="#dce4ec"/><text x="20" y="5" font-size="15">${zh ? name : en}</text><g fill="${color}">${marks}</g></g>`
    }).join('')}</svg>`
}
