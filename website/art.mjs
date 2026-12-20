// Regenerate all tracked diagrams with npm run figures --prefix website.
import { writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { arrow, flow, group, icon, mid, panel, row, rule, svg, text, wire } from './figures/drawing.mjs'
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
export function cards(compact) {
  const columns = compact ? 3 : 6
  const width = 780 / columns
  return sources.map(([label,detail,group,id,shape],i)=>({
    label,detail,group,id,shape,
    x:10 + i%columns * width + 2, y:110 + Math.floor(i/columns)*140,
    w:width-4, h:compact ? 130 : 144
  }))
}

export function illustration(compact=false) {
  const nodes = cards(compact)
  const header = icon('agent',compact?272:308,13,compact?65:54) +
    text(compact?365:380,compact?66:54,'Agents','title','start',compact?48:38)
  const tiles = row(nodes,({x,y,w,shape,label},i)=>{
    const cx = x+w/2
    const side = compact ? 80 : 78
    return group(cx,y,panel(-side/2,0,side,side,i%4,'blue') +
      icon(shape,-23,side/2-23,46) + mid(0,compact?119:111,label,'',compact?34:20))
  })
  const inputs = compact
    ? flow('M400 83V110M140 110Q140 97 153 97H647Q660 97 660 110',0,'blue')
    : row(nodes,({x,w},i)=>{
      const center = x+w/2
      const sign = center<400?-1:1
      return flow(`M400 72Q400 88 ${400+sign*16} 88H${center-sign*15}Q${center} 88 ${center} 103V110`,i%4,'blue')
    })
  const local = compact
    ? arrow(400,385,44,2,'accent',true) + panel(95,445,610,94,3) +
      icon('folder',133,464,54,'accent') + text(211,506,'Local workspace','heading','start',43)
    : flow('M75 239Q75 256 92 256H708Q725 256 725 239M335 239V256M465 239V256M205 239V256M595 239V256',1) +
      arrow(240,256,43,1,'accent',true) +
      panel(22,310,435,222,2) + icon('cli',44,326,34,'accent') +
      text(92,353,'Finance MCP','heading') + text(432,352,'CLI / MCP','code accent','end',18) +
      rule('M42 372H437') +
      row(['news_catalog','market_catalog','tushare_catalog'],(cmd,i)=>
        text(45,411+i*44,'$','code accent') + text(74,411+i*44,'finance-mcp','code') +
        text(219,411+i*44,cmd,'code string')) +
      arrow(458,421,66,2) + panel(534,310,244,222,3) +
      icon('folder',554,326,33,'accent') + text(600,352,'Workspace','heading') +
      rule('M554 372H758') + text(556,406,'resource/','code accent strong','start',22) +
      wire('M567 420V506h17m-17-33h17m-17-33h17') +
      row(['news/','market/','tushare/'],(dir,i)=>text(594,446+33*i,dir,'code string', 'start',21))
  return svg(800,596,'One place for financial data',
    nodes.map(n=>n.label+' — '+n.detail).join('. ')+'. Finance MCP collects data in a local workspace.',
    [header,inputs,tiles,local].join('\n  '))
}

export function readmeCatalog(rows) {
  const columns = [
    ['tushare','Tushare APIs','Stocks, ETFs, indices','Macro data and rates','stocks'],
    ['market','Price datasets','BTC, WTI crude oil','Gold and silver','trend'],
    ['news','News feeds','CLS, NBS, Fed, ECB','HKMA and more','news'],
    ['calendar','Calendars','NBS releases','FOMC meetings','calendar']
  ]
  const counts = columns.map(([group])=>rows.filter(r=>r.group===group).length)
  if (counts.reduce((a,b)=>a+b,0)!==rows.length) throw Error('Missing README source group')
  const title = rows.length+' financial data entries'
  return svg(1120,359,title,columns.map(([,name],i)=>counts[i]+' '+name).join(', '),
    icon('agent',321,8,52)+text(395,47,title,'title')+
    row(columns,([,name,first,second,shape],i)=>{
      const x = 143+278*i
      const sign = i<2?-1:1
      const path = `M560 68Q560 85 ${560+sign*17} 85H${x-sign*17}Q${x} 85 ${x} 102V118`
      return flow(path,i) + group(x,118,panel(-127,0,254,215,i)+
        icon(shape,-97,24,45,'accent')+text(-29,63,counts[i],'title','start',48)+
        text(-99,105,name,'heading','start',25)+rule('M-100 125H100')+
        text(-99,160,first,'note')+text(-99,189,second,'note'))
    }))
}

function branding() {
  // The two candle wicks and the shorter crossbar form the Finance F.
  const mark = `<g stroke-width="6">
    <path stroke="var(--icon)" d="M22 82V21Q22 16 27 16H107L94 35H43V82ZM32 82V99"/>
    <path stroke="var(--accent)" d="M62 53H97L86 70H62ZM73 44V53M73 70V84"/>
  </g>`
  return {
    'assets/mark.svg':svg(124,114,'Finance MCP','Two candlesticks form the letter F.',mark,{animated:false}),
    'figure/logo.svg':svg(780,138,'Finance MCP','Candlestick monogram and wordmark.',
      group(0,9,mark)+'<text x="134" y="105" class="title">Finance <tspan class="accent">MCP</tspan></text>',
      {animated:false,css:'\n    .title { font-size:106px; letter-spacing:-4px }'}),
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
