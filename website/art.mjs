// Regenerate all tracked diagrams with npm run figures --prefix website.
import { writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { group, icon, mid, row, svg, text, wire } from './figures/drawing.mjs'
import { badge, brandIcon, circuit, frame, hub, hubSvg } from './figures/hub.mjs'
import { guides } from './figures/guides.mjs'
import { chart, tushareMap } from './figures/tushare.mjs'

const sources = [
  ['Tushare','Stocks and ETFs','tushare','daily','stocks'],
  ['Macro','CPI and GDP','tushare','cn_cpi','bank'],
  ['Crypto','Binance BTC','market','binance_daily','btc'],
  ['Commodities','Oil and metals','market','wti_daily','gold'],
  ['News','CLS and Fed','news','cls','news'],
  ['Calendars','NBS and FOMC','calendar','nbs_calendar','calendar']
]

// Geometry drives both the SVG and its accessible HTML links.
export function cards(compact=false) {
  const colors = ['blue','purple','gold','teal','teal','blue']
  return sources.map(([label,detail,group,id,shape],i)=>{
    const middle = i===2 || i===3
    const w = compact ? [211,211,189,242,211,211][i] : 220
    const inset = middle ? 9 : 46
    return {label,detail,group,id,shape,color:`var(--${colors[i]})`,
      x:i%2?800-inset-w:inset, y: [52,246,440][Math.floor(i/2)] - (compact?14:0), w, h:compact?118:90}
  })
}

export function illustration(compact=false) {
  const nodes = cards(compact)
  const tracks = row(nodes,({x,y,w,h,color},i)=>{
    const sign = i%2 ? -1 : 1
    const start = sign===1?x+w:x
    const cy = y+h/2
    const path = i<2
      ? `M${start} ${cy}h${sign*12}q${sign*20} 0 ${sign*20} 20V211q0 26 ${sign*18} 38L400 311`
      : i<4 ? `M${start} ${cy}h${sign*8}q${sign*14} 0 ${sign*28} 7L400 367`
      : `M${start} ${cy}h${sign*12}q${sign*20} 0 ${sign*20}-20V437q0-12 ${sign*16}-20L400 380`
    return circuit(path,i,color)
  })
  const tiles = row(nodes,({x,y,w,h,shape,color,label,detail})=>group(x,y,
    frame(w,h,compact?26:20)+(compact?
      `<g style="--symbol:${color}" stroke-width="2">${icon(shape,w/2-23,14,46,'symbol')}</g>`+mid(w/2,99,label,'',32):
      badge(shape,color,14,21,48)+text(75,41,label,'','start',22)+text(75,66,detail,'note'))))
  const rings = `<g stroke="var(--line)" stroke-width="1.5">
    <ellipse cx="400" cy="343" rx="158" ry="102" opacity=".30" stroke-dasharray="2 8"/>
    <ellipse cx="400" cy="343" rx="148" ry="91" opacity=".32"/>
  </g>`
  return hubSvg(800,596,'Financial data sources in Finance MCP',
    nodes.map(n=>n.label+' — '+n.detail).join('. ')+'. Finance MCP collects data in a local workspace.',
    (compact?'':rings)+tracks+hub(400,315,compact ? .87 : 1)+tiles)
}

export function readmeCatalog(rows) {
  const columns = [
    ['tushare','Tushare APIs','Stocks, ETFs, indices','Macro data and rates','stocks','blue'],
    ['market','Price datasets','BTC, WTI crude oil','Gold and silver','trend','purple'],
    ['news','News feeds','CLS, NBS, Fed, ECB','HKMA and more','news','teal'],
    ['calendar','Calendars','NBS releases','FOMC meetings','calendar','gold']
  ]
  const counts = columns.map(([group])=>rows.filter(r=>r.group===group).length)
  if (counts.reduce((a,b)=>a+b,0)!==rows.length) throw Error('Missing README source group')
  const title = rows.length+' financial data entries'
  const tracks = row(columns,([,,,,,tone],i)=>{
    const sign = i%2 ? -1 : 1
    const path = i<2
      ? `M${560-sign*213} 106h${sign*28}q${sign*22} 0 ${sign*22} 22v36q0 18 ${sign*16} 27L560 265`
      : `M${560-sign*213} 314h${sign*32}q${sign*21} 0 ${sign*40}-9L560 242`
    return circuit(path,i,`var(--${tone})`)
  })
  const tiles = row(columns,([,name,first,second,shape,tone],i)=>group(i%2?773:17,i<2?23:231,
    frame(330,166,22)+badge(shape,`var(--${tone})`,22,21,48)+
    text(86,62,counts[i],'count')+text(i?126:179,58,name,'','start',22)+
    text(25,107,first,'note','start',21)+text(25,137,second,'note','start',21)))
  return hubSvg(1120,420,title,columns.map(([,name],i)=>counts[i]+' '+name).join(', '),
    tracks+hub(560,202,.91)+tiles+mid(560,388,rows.length+' catalog entries','',26))
}

function branding() {
  return {
    'assets/mark.svg':brandIcon,
    'assets/streams.svg':svg(1600,800,'Data routes','Branches connect data providers.',
      wire('M0 740H86q20 0 20-20v-18q0-20 20-20h68M0 740h56q18 0 18 18v42M1600 54h-185q-18 0-18-18V0m203 54h-70q-18 0-18 18v30q0 18-18 18h-32')+
      '<g class="wire"><circle cx="200" cy="682" r="6"/><circle cx="1456" cy="120" r="6"/></g>',
      {animated:false,stretch:true})
  }
}

export function figures(rows) {
  const timeline = chart()
  const diagrams = {
    ...guides(),
    'finance-mcp-animated':illustration(),
    'finance-flow-compact':illustration(true),
    'readme-catalog':readmeCatalog(rows),
    'tushare-map':tushareMap(rows.filter(r=>r.group==='tushare')),
    // Both published URLs use English labels, including the Chinese guide.
    'tushare-en':timeline, 'tushare-zh':timeline
  }
  const files = branding()
  for (const [name,content] of Object.entries(diagrams)) files['figure/'+name+'.svg'] = content
  return files
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const { records } = await import('./sources.mjs')
  for (const [path,content] of Object.entries(figures(records(en=>en)))) {
    const base = path.startsWith('figure/') ? '../docs/' : './'
    writeFileSync(new URL(base+path, import.meta.url),content)
  }
}
