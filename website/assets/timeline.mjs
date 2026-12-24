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
    ['ETF 份额', 'ETF shares', open ? [555, ...post] : []],
    ['ETF 历史分钟线', 'ETF minutes', open ? [1230] : []]
  ]
}

export function marketForGroup(i) {
  return i === 0 ? 'global' : i < 4 ? 'us' : i < 7 ? 'hk' : i < 10 ? 'cn' : i < 16 ? 'stock' : 'etf'
}

// Combine consecutive minutes in live feeds, keeping the final snapshot separate.
export function intervals(points) {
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
