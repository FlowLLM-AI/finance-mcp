// Keep both examples readable without motion in cached README previews.
import { group, icon, mid, row, svg, text } from './drawing.mjs'
import { brandTile } from './hub.mjs'

const style = `
    :root{--purple:#6747be;--text:#132b4d;--accent:#007c72;--blue:#225dd1;--amber:#aa5700}
    @media(prefers-color-scheme:dark){
      :root{--purple:#c2afff;--text:#edf4ff;--accent:#59e2ca;--blue:#86b7ff;--amber:#ffbd64}
    }
    .purple{fill:var(--purple)}
    .card{fill:currentColor;fill-opacity:.042;stroke:currentColor;stroke-width:1.8;stroke-opacity:.41}
    .route{stroke:var(--conn);stroke-width:2}
    .signal{stroke:currentColor;stroke-width:4;stroke-dasharray:17 120;opacity:0}
    .shine{fill:currentColor;opacity:.08}
    .candle{fill:currentColor;stroke:currentColor;stroke-width:2.5}
    .scan{stroke:var(--blue);stroke-width:3;opacity:0}
    .answer{font-weight:750;letter-spacing:-.7px}
    .code{letter-spacing:-1px}
    @media(prefers-reduced-motion:no-preference){
      .signal,.shine,.scan,.eyes,.spotlight{
        animation-duration:12s;animation-delay:var(--delay);animation-iteration-count:2
      }
      .signal{animation-name:deliver}
      .shine{animation-name:highlight}
      .scan{animation-name:scan}
      .eyes{transform-box:fill-box;transform-origin:center;animation-name:blink}
      .spotlight{animation-name:pick}
      @keyframes deliver{
        0%{stroke-dashoffset:18;opacity:0}1%,8%{opacity:1}10%,100%{stroke-dashoffset:-100;opacity:0}
      }
      @keyframes highlight{0%,22%,100%{opacity:.08}4%,15%{opacity:.26}}
      @keyframes scan{
        0%{opacity:0;transform:translateX(0)}2%{opacity:.7}
        12%,16%{transform:translateX(165px);opacity:.4}23%,100%{transform:translateX(330px);opacity:0}
      }
      @keyframes blink{1%{transform:scaleY(.15)}2%,100%{transform:scaleY(1)}}
      @keyframes pick{0%,20%,100%{stroke-opacity:.4}4%,15%{stroke-opacity:1;stroke-width:3}}
    }`

function route(d,x,y,tone,time) {
  return `<g style="color:var(--${tone});--delay:${time}s">
    <path d="${d}" class="route"/><path d="${d}" class="signal" pathLength="100"/>
    <path class="route" d="M${x-8} ${y-7}l8 7-8 7"/>
  </g>`
}

function box(x,y,w,h,tone,time,contents) {
  return `<g transform="translate(${x} ${y})" style="color:var(--${tone});--delay:${time}s">
    <rect class="card spotlight" rx="20" width="${w}" height="${h}"/>
    ${contents}
  </g>`
}

function feeds(rows) {
  const list = [
    ['news','News feeds','news','blue'],
    ['calendar','Calendars','calendar','purple'],
    ['market','Price datasets','trend','accent'],
    ['tushare','Tushare APIs','stocks','blue']
  ]
  const trunk = '<path class="route" d="M312 170V377"/>'
  return trunk + row(list,([key,label,symbol,tone],i)=>{
    const count = rows.filter(r=>r.group===key).length
    const y = [126,215,333,422][i]
    const time = Math.floor(i/2)*5.7 + (i%2)*.38
    return box(10,y-37,274,74,tone,time,
      `<circle class="shine" cx="37" cy="37" r="24"/>`+icon(symbol,21,21,32,tone)+
      text(71,46,count+' '+label,'','start',23))+
      route(`M285 ${y}h12q15 0 15 ${i%2?-15:15}V${i<2?170:377}H341`,341,i<2?170:377,tone,time+.47)
  })
}

function news() {
  return box(349,89,381,163,'blue',1.5,
    mid(190,39,'CLS headline','heading')+
    row([['10:03','Original','blue'],['10:09','Correction','purple']],([stamp,label,tone],i)=>
      `<g style="color:var(--${tone});--delay:${1.75+i*.89}s">
        <rect class="shine" x="${14+i*188}" y="57" rx="12" width="165" height="91"/>
        ${mid(96+i*188,93,stamp,'code strong '+tone,27)}
        ${mid(96+i*188,128,label,'',24)}
      </g>`)+
    '<path class="route" d="M185 103h11m-6-6 6 6-6 6"/>')
}

function candles() {
  const bars = [[98,22],[85,17],[78,32],null,[96,19],[85,25],[70,23]]
  return box(349,296,381,163,'accent',7,
    mid(190,39,'BTC minutes','heading')+
    '<path class="rule" stroke-dasharray="3 8" d="M23 68H357M23 95H357M23 122H357"/>'+
    row(bars,(bar,i)=>group(43+i*49,0,bar?
      `<g class="candle" style="color:var(--${i===2||i===4?'blue':'accent'})">
        <path d="M0 ${bar[0]-11}v${bar[1]+21}"/><rect x="-10" y="${bar[0]}" width="20" height="${bar[1]}" rx="3"/>
      </g>`:
      `<g style="color:var(--amber);--delay:8.5s">
        <rect class="shine" x="-19" y="58" width="38" height="73" rx="7"/>
        <rect class="spotlight" x="-13" y="68" width="26" height="52" rx="4" stroke="currentColor" stroke-width="2.5" stroke-dasharray="5 6"/>
        ${mid(0,103,'?','amber',25)}
      </g>`))+
    '<path d="M25 55v75" class="scan" style="--delay:7.1s"/>'+
    row([0,3,6],(n,i)=>mid(48+i*142,154,'12:0'+n,'code '+(n===3?'amber strong':'note'),21)))
}

function checks() {
  return row([
    ['news_read','At 10:05','Original','blue',3.25],
    ['market_coverage','Missing','12:03 UTC','amber',9.05]
  ],([job,label,result,tone,time],i)=>{
    const y=89+207*i
    return route(`M731 ${y+81}h58`,789,y+81,tone,time)+
      box(798,y,268,163,tone,time+1,
        mid(134,38,job,'code strong '+tone,22)+
        '<path d="M15 55H253" class="rule"/>'+
        mid(134,94,label,'note',25)+
        '<rect class="shine" x="32" y="105" width="204" height="46" rx="12"/>'+
        mid(134,138,result,'answer '+tone,30))
  })
}

export function readmeCatalog(rows) {
  const header = icon('download',32,21,35,'blue')+text(78,49,rows.length+' entries','heading')+
    '<g transform="translate(388 13) scale(.37)">'+brandTile+'</g>'+text(450,49,'Archive examples','heading')+
    '<g style="--delay:4.6s">'+icon('agent',815,17,42,'accent')+'</g>'+text(870,49,'Agent checks','heading')
  return svg(1076,476,'From collection to an agent’s answer',
    'A CLS correction arrives at 10:09, so a 10:05 replay returns the 10:03 original. A BTC coverage check finds a missing minute at 12:03 UTC.',
    header+feeds(rows)+news()+candles()+checks(),{css:style,animated:false})
}
