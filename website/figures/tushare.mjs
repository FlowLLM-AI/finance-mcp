import { clock, intervals, marketForGroup, schedule } from '../assets/timeline.mjs'
import { arrow, group, icon, mid, panel, row, rule, svg, text, wire } from './drawing.mjs'

export function tushareMap(rows) {
  const dedicated = rows.filter(item=>item.dedicated)
  const markets = [
    ['a_stock','A-shares'],['a_etf','China ETFs'],['a_index','China indices'],
    ['hk','Hong Kong'],['us','US'],['global','Global indices']
  ]
  const groups = schedule().length
  const title = 'What is in the Tushare catalog?'
  const note = '53 dedicated APIs run on a schedule. Call rt_k and rt_etf_k on demand.'
  return svg(960,460,title,note,
    icon('list',18,11,39,'accent')+text(74,44,title,'title')+
    panel(14,140,224,194,0)+icon('store',103,159,46,'accent')+
    mid(126,252,rows.length+' APIs','title')+mid(126,299,rows.filter(r=>r.live).length+' live APIs','code accent',22)+
    arrow(240,236,55,0)+panel(304,80,300,310,1)+
    text(327,121,dedicated.length+' dedicated','heading')+rule('M326 141H582')+
    row(markets,([code,name],i)=>text(327,176+i*37,name,'','start',21)+
      text(573,176+i*37,dedicated.filter(r=>r.market===code).length,'code accent strong','end',22))+
    arrow(606,147,50,2)+panel(666,80,280,126,2)+
    text(687,117,groups+' download groups','', 'start',22)+
    text(687,153,'13 Tushare cron jobs','note')+text(687,182,'Enabled by default','note accent')+
    wire('M126 334v66q0 16 16 16h485q16 0 16-16v-68q0-15 13-15m-7-7 7 7-7 7')+
    panel(666,236,280,154,3,'blue')+text(687,277,(rows.length-dedicated.length)+' general','heading')+
    text(687,315,'Use provider parameters','note')+text(687,343,'for dates and symbols.','note')+
    text(687,373,'No dedicated schedule','note blue')+mid(480,450,note,'note'))
}

// Discrete requests are dots. Solid segments denote consecutive live minutes.
export function chart() {
  const rows = schedule()
  const x = t => +(238+t*0.65625).toFixed(2)
  const colors = {global:'amber',us:'blue',hk:'string',cn:'accent',stock:'blue',etf:'accent'}
  const title = 'Tushare schedule'
  const height = 224 + rows.length*36
  return svg(1240,height,title,'Beijing time on a regular mainland trading day with the US winter schedule.',
    icon('clock',19,12,39,'accent')+text(73,44,title,'title')+
    text(1208,40,'Beijing time  ·  Regular sessions  ·  US winter hours','note','end',20)+
    `<path d="M${x(560)} 147H${x(910)}V${height-77}H${x(560)}Z" fill="var(--accent)" opacity=".09"/>`+
    wire(`M${x(560)} 102v-9H${x(910)}v9`)+mid(x(735),80,'09:20–15:10','code strong accent',21)+
    text(18,135,'Collection group','note')+
    row(Array.from({length:9},(_,i)=>i*180),t=>
      rule(`M${x(t)} 149V${height-77}`)+mid(x(t),136,clock(t),'code',18))+
    row(rows,([,name,points],i)=>{
      const tone = colors[marketForGroup(i)]
      const marks = row(intervals(points),({start,end})=>start===end
        ? `<circle cx="${x(start)}" r="4.5" fill="var(--${tone})"/>`
        : `<path d="M${x(start)} 0H${x(end)}" stroke="var(--${tone})" stroke-width="8"/>`)
      return group(0,170+i*36,text(18,6,name,'','start',19)+rule(`M${x(0)} 0H${x(1440)}`)+marks)
    })+
    group(20,height-32,
      '<circle cx="8" r="5" fill="var(--blue)"/>'+text(29,7,'Scheduled request','note')+
      '<path d="M289 0h44" stroke="var(--blue)" stroke-width="8"/>'+text(355,7,'Consecutive minutes','note')+
      '<path d="M638 -12h32v24h-32z" fill="var(--accent)" opacity=".18"/>'+text(688,7,'Protected window for live collection','note')),
    {animated:false})
}
