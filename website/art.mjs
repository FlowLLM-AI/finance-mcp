// Source map for the landing page and both READMEs. Run node website/art.mjs after changing it.
import { writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

export const sources = [
  ['Tushare','Stocks · ETFs · Index','tushare','daily','#1371ed','M4 20V10m6 10V4m6 16v-6m6 6V7'],
  ['Macro','CPI · GDP · Rates','tushare','cn_cpi','#6559ec','M2 9l10-6 10 6H2zm3 4v5m5-5v5m5-5v5m5-5v5M2 21h20'],
  ['Crypto','Binance · BTC','market','binance_daily','#e1870a','M7 6h7a3 3 0 010 6H9m0-6v12m-2 0h8a3 3 0 000-6h-4m0-9v3m3-3v3m-3 12v3m3-3v3'],
  ['Commodities','WTI · Gold · Silver','market','wti_daily','#009d9c','M8 5h8l2 6H6zm-4 9h6l1 6H2zm10 0h6l2 6h-9z'],
  ['News','CLS · Fed · ECB','news','cls','#008cb6','M4 4h14v15a2 2 0 004 0V9M4 4v15a2 2 0 002 2h14M8 9h6m-6 4h6m-6 4h3'],
  ['Calendars','NBS · FOMC','calendar','nbs_calendar','#7759ec','M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2zM7 3v5m10-5v5M3 11h18m-13 5h2m4 0h2']
]

export function cards(compact) {
  return sources.map(([label,detail,group,id,color,icon],i)=>{
    const mid = i===2 || i===3
    const w = compact ? [194,174,150,239,140,218][i] : 222
    const x = i%2 ? 800-w-(mid?5:65) : mid?5:65
    return {label,detail,group,id,color,icon,x,y:[54,54,258,258,462,462][i],w,h:80}
  })
}

const repeat = (n,fn) => Array.from({length:n},(_,i)=>fn(i)).join('')
function gradient(id,colors,diagonal=false) {
  return `<linearGradient id="${id}" x2="1" y2="${diagonal?1:0}">${colors.map((color,i)=>
    `<stop offset="${(i/(colors.length-1)).toFixed(3)}" stop-color="#${color}"/>`).join('')}</linearGradient>`
}

function disk(top,level) {
  const side = 'M-157 0a157 74 0 0 0 314 0v49a157 74 0 0 1-314 0Z'
  const arc = 'M-157 0a157 74 0 0 0 314 0'
  return `<g transform="translate(400 ${top})">
    <path d="${side}" fill="url(#steel)" stroke="#5aa9f9"/>
    <path d="${arc}" transform="translate(0 44)" fill="none" stroke="url(#edge)" stroke-width="3"/>
    <path d="${arc}" transform="translate(0 50)" fill="none" stroke="#10108e" stroke-opacity=".7" stroke-width="3"/>
    <path d="${arc}" transform="translate(0 39)" fill="none" stroke="#fff" stroke-opacity=".38" stroke-width="1"/>
    <path d="${arc}" transform="translate(0 15)" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="19"/>
    <g fill="#86fff0">${repeat(3,i=>`<circle cx="${-84+i*15}" cy="${83+i*3}" r="3.3" class="led" style="animation-delay:-${i+level}s"/>`)}</g>
    <path d="M49 92q45-7 69-21" fill="none" stroke="#8acfff" stroke-width="5" stroke-dasharray="1 3"/>
    <ellipse rx="157" ry="74" fill="url(#${level?'lower':'glass'})" stroke="url(#edge)" stroke-width="3"/>
    <ellipse rx="150" ry="68" fill="none" stroke="white" stroke-opacity=".45"/>
    ${level ? '<ellipse rx="144" ry="64" fill="#0a116f" opacity=".68"/>' : `<ellipse rx="149" ry="67" fill="url(#grid)"/>
    <path d="M-148-21Q-102-76 17-72" stroke="white" stroke-width="2" stroke-linecap="round" fill="none"/>`}
  </g>`
}

function card({x,y,w,h,label,detail,color,icon},compact) {
  return `<g transform="translate(${x} ${y})">
    <rect width="${w}" height="${h}" rx="19" class="panel" filter="url(#soft)"/>${compact?'':`
    <g transform="translate(13 20)">
      <rect width="40" height="40" rx="13" fill="${color}" opacity=".11"/>
      <path transform="translate(6 6) scale(1.15)" d="${icon}" fill="none" stroke="${color}" stroke-linejoin="round" stroke-linecap="round" stroke-width="2.1"/></g>`}
    ${compact ? `<text x="${w/2}" y="50" text-anchor="middle" font-size="33">${label}</text>` :
    `<text x="64" y="35" font-size="21">${label}</text>
    <text x="64" y="59" font-size="15" class="detail">${detail}</text>`}
  </g>`
}

function storageIcon() {
  const candles = [[337,225,50],[377,199,58],[417,212,40],[457,176,70]]
  return `  <ellipse cx="406" cy="427" rx="139" ry="35" fill="#4253f9" opacity=".45" filter="url(#shadow)"/>
  ${[2,1,0].map(i=>disk(233+58*i,i)).join('')}
  ${candles.map(([x,y,h])=>`<g transform="translate(${x} ${y})">
    <rect x="-11" y="3" width="27" height="${h}" rx="6" fill="#033ec4"/>
    <path d="M0-14V${h+13}" stroke="#e7ffff" stroke-width="6" stroke-linecap="round"/>
    <rect x="-14" width="27" height="${h}" rx="5" fill="url(#candle)" stroke="white" stroke-width="2"/>
  </g>`).join('')}
  <use href="#star" x="277" y="187" class="spark"/><use href="#star" x="512" y="400" class="spark" style="animation-delay:-2s"/>
`
}

function sharedDefinitions() {
  return `  <style>
    :root{color-scheme:light dark}
    text{font-family:Inter,-apple-system,BlinkMacSystemFont,Arial,sans-serif;font-weight:650;fill:#142b55;letter-spacing:-.45px}
    .detail{font-weight:500;fill:#4e6286;letter-spacing:-.2px}
    .panel{fill:#ffffff;stroke:#dce8ff}
    @media(prefers-color-scheme:dark){.panel{fill:#101e3b;stroke:#38548b}text{fill:#f5faff}.detail{fill:#c2d3f6}}
    .pulse{stroke-dasharray:12 116;stroke-dashoffset:12}
    @media(prefers-reduced-motion:no-preference){
      .pulse{animation:inbound 4s ease-in-out infinite}
      .led{animation:blink 3s ease-in-out infinite}
      .spark{animation:blink 5s ease-in-out infinite}
    }
    @keyframes inbound{0%,12%{stroke-dashoffset:12}75%,100%{stroke-dashoffset:-100}}
    @keyframes blink{50%{opacity:.18}}
  </style>
  <defs>
    ${gradient('steel',['0c5ed6','34c9f6','128ae7','1246d4','142996','18258b','3420cf','6e40f2','2916a7'])}
    ${gradient('edge',['45ffff','cefbff','53caff','69a0ff','e0bfff'])}
    ${gradient('glass',['39fada','0fd0f8','1571f8','3a41eb','873ffc'],true)}
    ${gradient('lower',['38f0ff','279fff','7044ff'])}
    ${gradient('candle',['ffffff','f8ffff','a0f2ff'],true)}
    <radialGradient id="glow"><stop stop-color="#268fff" stop-opacity=".62"/><stop offset="1" stop-color="#4688f7" stop-opacity="0"/></radialGradient>
    <filter id="soft" x="-30%" y="-50%" width="160%" height="220%"><feDropShadow dx="1" dy="10" stdDeviation="12" flood-color="#113f9c" flood-opacity=".17"/></filter>
    <filter id="shadow" x="-80%" y="-120%" width="260%" height="340%"><feGaussianBlur stdDeviation="14"/></filter>
    <pattern id="grid" width="38" height="24" patternUnits="userSpaceOnUse"><path d="M0 0L38 24M38 0L0 24" stroke="white" stroke-opacity=".14" stroke-width="1"/></pattern>
    <path id="star" d="M-23 0Q-1-1 0-20Q1-1 23 0Q1 1 0 20Q-1 1-23 0" fill="white"/>
  </defs>
`
}

export function illustration(compact=false) {
  const nodes = cards(compact)
  const paths = nodes.map(({x,y,w},i)=>{
    const sign = i%2?1:-1
    const start = sign===1?x:x+w
    const end = 400+sign*94
    return i===2||i===3 ? `M${start} 298H400` :
      `M${start} ${y+40}H${end+sign*12}Q${end} ${y+40} ${end} ${y+40+(i<2?15:-15)}V300`
  })
  return `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="596" viewBox="0 0 800 596" role="img" aria-labelledby="title desc">
  <title id="title">One place for financial data</title>
  <desc id="desc">${nodes.map(n=>n.label+' — '+n.detail).join('. ')}. Scheduled downloads flow into local storage.</desc>
${sharedDefinitions()}  <ellipse cx="400" cy="320" rx="360" ry="264" fill="url(#glow)" opacity=".6"/>
  <g fill="none" stroke="#659ff7">
    ${repeat(3,i=>`<ellipse cx="400" cy="298" rx="${259+i*33}" ry="${175+i*29}" stroke-dasharray="${i===1?'3 7':'none'}" stroke-opacity="${i===1?'.53':'.21'}"/>`)}
    ${paths.map((path,i)=>`<path d="${path}" stroke-width="1.8" stroke-opacity=".75"/>
    <path class="pulse" d="${path}" pathLength="100" stroke-linecap="round" stroke="${i%2?'#8860fa':'#00c9ee'}" stroke-width="4" style="animation-delay:-${i*.6}s"/>`).join('')}
  </g>
${storageIcon()}  ${nodes.map(n=>card(n,compact)).join('')}
</svg>
`
}

// The repository has a wide column and no interactive hotspots.
// Derive the four mutually exclusive counts from the same rows as the site.
export function readmeCatalog(rows) {
  const panels = [
    ['tushare','Tushare APIs','Stocks · ETFs · Indices','Financials · Macro · Rates'],
    ['market','Price datasets','BTC minutes &amp; daily bars','WTI · Gold · Silver'],
    ['news','News feeds','CLS · NBS · Fed · ECB','HKMA · China News · CoinDesk'],
    ['calendar','Calendars','NBS release schedule','FOMC meetings']
  ]
  const counts = panels.map(([group])=>rows.filter(row=>row.group===group).length)
  if (counts.reduce((a,b)=>a+b,0)!==rows.length) throw Error('Missing README source group')
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="444" viewBox="0 0 1120 444" role="img" aria-labelledby="title desc">
  <title id="title">${rows.length} financial data entries</title>
  <desc id="desc">${panels.map(([,label],i)=>counts[i]+' '+label).join(', ')}. Discover data, manage downloads and check the data guides.</desc>
${sharedDefinitions()}  <style>
    .canvas{fill:#f1f7ff;stroke:#d8e7fb}
    .number{font-size:39px;letter-spacing:-1.8px;font-weight:700;fill:#2563e8}
    .name{font-size:25px}.detail{font-size:20px}
    .caption{font:600 17px ui-monospace,monospace;letter-spacing:1.5px;fill:#2e5085}
    @media(prefers-color-scheme:dark){.canvas{fill:#0c1830;stroke:#26385c}.number{fill:#83bcff}.caption{fill:#b9dafe}}
  </style>
  <defs>
    <pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle r="1" cx="10" cy="10" fill="#4f90df" opacity=".22"/></pattern>
    <clipPath id="frame"><rect x="1" y="1" width="1118" height="442" rx="28"/></clipPath>
  </defs>
  <rect x="1" y="1" width="1118" height="442" rx="28" class="canvas"/>
  <g clip-path="url(#frame)">
    <rect width="1120" height="444" fill="url(#dots)"/>
    <ellipse cx="560" cy="222" rx="415" ry="303" fill="url(#glow)" opacity=".44"/>
    <g fill="none" stroke="#5799fe" stroke-width="1">
      ${repeat(4,i=>`<circle cx="560" cy="220" r="${164+i*39}" stroke-opacity=".23" stroke-dasharray="${i%2?'4 7':'none'}"/>`)}
    </g>
  </g>
  ${panels.map(([group,label,line1,line2],i)=>{
    const right = i>1
    const x = right ? 759 : 31
    const y = i%2===0 ? 44 : 242
    const path = `M${right?759:361} ${y+79} h${right?-24:24} q${right?-15:15} 0 ${right?-25:25} ${i%2?-12:12} L560 214`
    const [, , , , color,shape] = sources.find(([, ,key])=>key===group)
    return `<g>
    <path d="${path}" fill="none" stroke="#6699e5" stroke-opacity=".7" stroke-width="2"/>
    <path d="${path}" pathLength="100" class="pulse" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round" style="animation-delay:-${i*.8}s"/>
    <g transform="translate(${x} ${y})">
      <rect width="330" height="158" rx="20" class="panel" filter="url(#soft)"/>
      <text x="22" y="51" class="number">${counts[i]}</text>
      <text x="${i===0?103:57}" y="49" class="name">${label}</text>
      <path d="${shape}" transform="translate(272 19) scale(1.55)" stroke="${color}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M22 70H308" stroke="#8aacd9" stroke-opacity=".36"/>
      <text x="22" y="103" class="detail">${line1}</text>
      <text x="22" y="132" class="detail">${line2}</text>
    </g></g>`
  }).join('\n  ')}
  <g transform="translate(220 -60) scale(.85)">${storageIcon()}</g>
  <rect x="425" y="364" width="270" height="39" rx="19" class="canvas"/>
  <text x="560" y="389" text-anchor="middle" class="caption">${rows.length} CATALOG ENTRIES</text>
</svg>
`
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const { records } = await import('./sources.mjs')
  const catalog = records(en=>en)
  writeFileSync(new URL('../docs/figure/readme-catalog.svg', import.meta.url), readmeCatalog(catalog))
  for (const [file,compact] of [['finance-mcp-animated',false],['finance-flow-compact',true]]) {
    writeFileSync(new URL('../docs/figure/'+file+'.svg',import.meta.url),illustration(compact))
  }
}
