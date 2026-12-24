// Standalone SVGs also render on GitHub and PyPI, without the site's stylesheets.
const palette = `
    :root {
      --text:#202933; --dim:#536578; --icon:#344453; --string:#445e87;
      --accent:#096f66; --blue:#315faf; --amber:#aa5e10; --panel:#c4d3df; --conn:#72879c; --wash:.055;
    }
    @media (prefers-color-scheme:dark) {
      :root {
        --text:#e1e7ee; --dim:#afc2d5; --icon:#ccd6e0; --string:#b0c6e6;
        --accent:#7ddaca; --blue:#96bfff; --amber:#ffc279; --panel:#465c73; --conn:#8ea6bb; --wash:.085;
      }
    }
    text { fill:var(--text); font:600 23px -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif }
    .heading { font-size:27px; font-weight:700; letter-spacing:-.55px }
    .title { font-size:34px; font-weight:700; letter-spacing:-1px }
    .note { font-size:20px; font-weight:500; fill:var(--dim) }
    .code { font:19px ui-monospace,"SFMono-Regular",Menlo,Consolas,"Liberation Mono",monospace }
    .strong { font-weight:700 }
    .accent { fill:var(--accent) }
    .string { fill:var(--string) }
    .blue { fill:var(--blue) }
    .amber { fill:var(--amber) }
    .panel,.rule { stroke:var(--panel); stroke-width:1.7 }
    .panel { fill:var(--highlight,var(--string)); fill-opacity:var(--wash) }
    .wire { stroke:var(--conn); stroke-width:2.2 }
    .symbol { stroke:var(--icon); stroke-width:1.8 }
    .flow { stroke:var(--highlight,var(--accent)); stroke-width:3.2; stroke-dasharray:6 11; opacity:0 }`

const motion = `
    @media(prefers-reduced-motion:no-preference){
      .flow { animation:dash 1.4s linear infinite, active 16s ease-in-out var(--at) infinite }
      .stage { animation:edge 16s ease-in-out var(--at) infinite }
      .eyes { animation:blink 8s ease-in-out infinite }
    }
    @keyframes dash { to { stroke-dashoffset:-34 } }
    @keyframes active { 0%,25%,100% { opacity:0 } 3%,22% { opacity:1 } }
    @keyframes edge {
      0%,25%,100% { stroke:var(--panel); stroke-width:1.7 }
      3%,22% { stroke:var(--highlight,var(--accent)); stroke-width:2.5 }
    }
    @keyframes blink { 0%,46%,50%,100% { opacity:1 } 48% { opacity:0 } }`

const escape = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')

export function svg(w,h,title,description,content,{css='',animated=true,stretch=false}={}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" ${stretch?'preserveAspectRatio="none"':`width="${w}" height="${h}"`} viewBox="0 0 ${w} ${h}" fill="none" stroke-linejoin="round" stroke-linecap="round" role="img" aria-labelledby="title desc">
  <title id="title">${escape(title)}</title>
  <desc id="desc">${escape(description)}</desc>
  <style>${palette}${css}${animated ? motion : ''}
  </style>
  ${content}
</svg>\n`
}

export function text(x,y,label,style='',anchor='start',size) {
  return `<text x="${x}" y="${y}" class="${style}" text-anchor="${anchor}"${size?` style="font-size:${size}px"`:''}>${escape(label)}</text>`
}
export const mid = (x,y,label,style,size) => text(x,y,label,style,'middle',size)
export const row = (list,draw) => list.map(draw).join('\n  ')
export const group = (x,y,content) => `<g transform="translate(${x} ${y})">${content}</g>`
const timing = (phase,tone) => `style="--at:${phase*4-16}s;--highlight:var(--${tone})"`
export function panel(x,y,w,h,phase,tone='accent') {
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="14" ${phase==null?'class="panel"':`class="panel stage" ${timing(phase,tone)}`}/>`
}
export const rule = d => `<path d="${d}" class="rule"/>`
export const wire = d => `<path d="${d}" class="wire"/>`
export function flow(d,phase=0,tone='accent') {
  return wire(d)+`<path d="${d}" class="flow" ${timing(phase,tone)}/>`
}
export function arrow(x,y,length,phase,tone='accent',down=false) {
  return group(x,y,`<g transform="rotate(${down?90:0})">${flow(`M0 0H${length}`,phase,tone)}${wire(`M${length-7} -7l7 7-7 7`)}</g>`)
}

// The same stroke grid is used for the small symbols, the wordmark and the hero.
const paths = {
  stocks:'M4 4v3m0 9v4M2 7h4v9H2zM12 2v3m0 7v5M10 5h4v7h-4zM20 7v4m0 8v3m-2-11h4v8h-4z',
  bank:'M2 9l10-6 10 6H2zm3 3v6m5-6v6m5-6v6m5-6v6M2 21h20',
  btc:'M6 5h8a3.5 3.5 0 0 1 0 7H9m0-7v14m-3 0h9a3.5 3.5 0 0 0 0-7h-2M10 2v3m4-3v3m-4 14v3m4-3v3',
  gold:'M8 4h8l2 6H6zm-4 9h6l1 6H2zm10 0h6l2 6h-9z',
  news:'M18 9h4v10a2 2 0 0 1-4 0V4H2v15a2 2 0 0 0 2 2h16M6 9h8m-8 4h8m-8 4h4',
  calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2zM7 3v5m10-5v5M3 11h18M7 16h2m5 0h2',
  clock:'M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M12 6v6l4 2',
  edit:'M13 5H4q-2 0-2 2v12q0 2 2 2h12q2 0 2-2v-5M8 16l1-4L19 2l3 3-10 10z',
  file:'M5 2h9l5 5v15H5zM14 2v5h5M9 12h6m-6 4h4',
  folder:'M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2zM2 10h20',
  store:'M3 6a9 3.5 0 1 1 18 0a9 3.5 0 1 1-18 0v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0',
  search:'M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0m-2 5 7 7',
  check:'M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M7 12l3 3 7-7',
  retry:'M3 10a9 9 0 1 1 2 8M3 4v6h6',
  list:'M8 5h13M8 12h13M8 19h13M3 5h.3M3 12h.3M3 19h.3',
  read:'M2 4q5-2 10 1 5-3 10-1v15q-5-2-10 1-5-3-10-1zM12 5v15M5 9l4 1m-4 3 4 1m6-4 4-1m-4 5 4-1',
  code:'M6 6l-5 6 5 6m12-12 5 6-5 6M14 2l-4 20',
  cli:'M3 5l7 7-7 7m10 0h8',
  download:'M12 3v12m-5-5 5 5 5-5M3 16v4h18v-4',
  plug:'M14 2l-4 4m12 4-4 4M8 4l12 12M9 5l-3 3a7 7 0 0 0 10 10l3-3M7 17l-5 5',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 15v2',
  trend:'M3 3v18h18M6 15l5-6 4 3 6-7',
  split:'M9 12H5m4-7v14m0-14h6m-6 14h6M5 12a2 2 0 1 1-4 0a2 2 0 1 1 4 0M21 5a3 3 0 1 1-6 0a3 3 0 1 1 6 0M21 19a3 3 0 1 1-6 0a3 3 0 1 1 6 0',
  agent:'M6 6h12q4 0 4 4v7q0 4-4 4H6q-4 0-4-4v-7q0-4 4-4zM12 6V2H9M0 12v3m24-3v3'
}
export function icon(name,x,y,size=36,tone='icon') {
  if (!paths[name]) throw Error('Unknown figure symbol '+name)
  return `<g transform="translate(${x} ${y}) scale(${+(size/24).toFixed(4)})" class="symbol" style="stroke:var(--${tone})"><path d="${paths[name]}"/>${name==='agent'?'<path d="M8 12v3m8-3v3" class="eyes"/>':''}</g>`
}
