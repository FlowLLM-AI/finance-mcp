// The original wordmark owns the monogram, including its two candle wicks.
// Inline it so the diagrams also work as standalone images on GitHub and PyPI.
import { readFileSync } from 'node:fs'
import { group, icon, row } from './drawing.mjs'

const logo = readFileSync(new URL('../../docs/figure/logo.svg', import.meta.url),'utf8')
const tile = logo.match(/<linearGradient id="tile"[^]*?<\/linearGradient>/)?.[0]
const mark = logo.match(/<g id="mark">[^]*?<\/g>/)?.[0]
if (!tile || !mark) throw Error('Expected the Finance MCP tile and mark in logo.svg')

export const brandTile = `<defs>${tile}</defs>
  ${mark}`

export const brandIcon = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" fill="none" role="img" aria-label="Finance MCP">
  ${brandTile}
</svg>\n`

const styles = `
    :root { --ink:#102345; --note:#4a6081; --line:#9ebef3; --face:#f1f7ff; --reflection:#fff; --blue:#2565f1; --purple:#7d51e8; --gold:#dd8200; --teal:#018f8d }
    @media (prefers-color-scheme:dark) {
      :root { --ink:#f0f6ff; --note:#bdd1ec; --line:#5278ad; --face:#182f55; --reflection:#568bd3; --blue:#68adff; --purple:#b59aff; --gold:#ffba54; --teal:#38dfce }
    }
    text { fill:var(--ink); font:650 23px -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif; letter-spacing:-.55px }
    .note { fill:var(--note); font-size:17px; font-weight:500; letter-spacing:-.2px }
    .count { font-weight:750; font-size:46px; letter-spacing:-1.6px }
    .packet { stroke-dasharray:7 112; stroke-dashoffset:10 }
    .spark { fill:#63cdff }
    @media(prefers-reduced-motion:no-preference){
      .packet { animation:transfer 4.8s cubic-bezier(.37,0,.46,1) var(--delay) infinite }
      .float { animation:float 5s ease-in-out infinite }
      .spark { animation:twinkle 3.6s ease-in-out var(--delay) infinite }
      .scan { animation:scan 7s linear infinite }
    }
    @keyframes transfer { 0%,8% { stroke-dashoffset:10 } 82%,100% { stroke-dashoffset:-102 } }
    @keyframes float { 0%,100% { transform:translateY(3px) } 50% { transform:translateY(-9px) } }
    @keyframes twinkle { 0%,100% { opacity:.12 } 50% { opacity:1 } }
    @keyframes scan { to { stroke-dashoffset:-100 } }`

const defs = `
    ${tile}
    ${mark}
    <linearGradient id="case" x2="0" y2="1">
      <stop stop-color="var(--reflection)" stop-opacity=".37"/>
      <stop offset="1" stop-color="var(--face)" stop-opacity=".46"/>
    </linearGradient>
    <linearGradient id="edge">
      <stop stop-color="#3dcfff"/><stop offset=".06" stop-color="#0579ff"/>
      <stop offset=".3" stop-color="#274df5"/><stop offset=".46" stop-color="#1478ff"/>
      <stop offset=".51" stop-color="#599fff"/><stop offset=".59" stop-color="#2047e5"/>
      <stop offset=".87" stop-color="#4422cf"/><stop offset="1" stop-color="#9770ff"/>
    </linearGradient>
    <linearGradient id="surface" x1=".1" y1=".1" x2=".9" y2=".9">
      <stop stop-color="#78fff6"/><stop offset=".32" stop-color="#26c9ff"/>
      <stop offset=".68" stop-color="#3376ff"/><stop offset="1" stop-color="#a572ff"/>
    </linearGradient>
    <linearGradient id="rim">
      <stop stop-color="#f0ffff"/><stop offset=".3" stop-color="#41fff4"/>
      <stop offset=".5" stop-color="#f2ffff"/><stop offset=".73" stop-color="#90ccff"/>
      <stop offset="1" stop-color="#eecaff"/>
    </linearGradient>
    <radialGradient id="beam">
      <stop stop-color="#fff"/><stop offset=".35" stop-color="#62ffff" stop-opacity=".95"/>
      <stop offset="1" stop-color="#1ad7ff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shade">
      <stop stop-color="#2746ec" stop-opacity=".44"/><stop offset="1" stop-color="#5574fa" stop-opacity="0"/>
    </radialGradient>
    <path id="deck" d="M-130-12L-23-67Q0-79 23-67L130-12Q153 0 130 12L23 67Q0 79-23 67L-130 12Q-153 0-130-12Z"/>
    <path id="lip" d="M-141.5 0Q-141.5 6-130 12L-23 67Q0 79 23 67L130 12Q141.5 6 141.5 0"/>
    <path id="glint" d="M0-12Q1-1 10 0Q1 1 0 12Q-1 1-10 0Q-1-1 0-12"/>
    <g id="layer">
      <path d="M-141.5 0H141.5V20Q141.5 26 130 32L23 87Q0 99-23 87L-130 32Q-141.5 26-141.5 20Z" fill="url(#edge)"/>
      <use href="#lip" y="18" stroke="#4736df" opacity=".45" stroke-width="3"/>
      <use href="#lip" y="20" stroke="url(#rim)" stroke-width="1.6"/>
      <use href="#deck" fill="url(#surface)" stroke="url(#rim)" stroke-width="2.7"/>
      <path d="M-112 33l28 14" stroke="#75ffed" stroke-width="4" stroke-dasharray="1 8"/>
      <path d="M70 53l45-23" stroke="#a3caff" stroke-width="4" stroke-dasharray="1 4"/>
    </g>`

export function hubSvg(w,h,title,description,body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none" stroke-linecap="round" stroke-linejoin="round" role="img" aria-labelledby="title desc">
  <title id="title">${title}</title>
  <desc id="desc">${description}</desc>
  <style>${styles}
  </style>
  <defs>${defs}
  </defs>
  ${body}
</svg>\n`
}

// All coordinates are relative to the centre of the top plate.
export function hub(x,y,scale=1) {
  const lights = [[-78,-173,1],[81,-137,.75],[131,-92,.6],[-117,-57,.5],[163,43,.72],[-154,52,.6]]
  return `<g transform="translate(${x} ${y}) scale(${scale})">
    <ellipse cy="100" rx="173" ry="68" fill="url(#shade)"/>
    <use href="#layer" y="69"/>
    <use href="#layer" y="35"/>
    <use href="#layer"/>
    <use href="#deck" transform="scale(.9)" stroke="white" opacity=".55" stroke-width="1.6"/>
    <ellipse rx="104" ry="51" fill="url(#beam)"/>
    <ellipse rx="78" ry="35" stroke="#c5ffff" stroke-width="1.6"/>
    <ellipse rx="85" ry="39" stroke="#fff" stroke-width="2.5" pathLength="100" stroke-dasharray="15 35" class="scan"/>
    <path d="M-52-90V0M-38-76V17M-19-72V8M21-76V9M40-90V21M52-88V-6" stroke="#9cffff" stroke-width="2" opacity=".8"/>
    <g class="float">
      <g transform="translate(-60 -174) scale(.9375)">
        <rect x="4" y="8" rx="33" width="120" height="120" fill="url(#edge)"/>
        <use href="#mark"/>
        <rect x="4" y="4" width="120" height="120" rx="33" stroke="url(#rim)" stroke-width="1.5"/>
      </g>
    </g>
    ${row(lights,([dx,dy,s],i)=>`<use href="#glint" class="spark" transform="translate(${dx} ${dy}) scale(${s})" style="--delay:-${i*.7}s"/>`)}
  </g>`
}

export function circuit(path,i,color) {
  return `<g stroke="${color}" style="--delay:-${(i*1.7)%4.8}s">
    <path d="${path}" opacity=".09" stroke-width="8"/>
    <path d="${path}" opacity=".48" stroke-width="1.8"/>
    <path d="${path}" pathLength="100" class="packet" stroke-width="4"/>
  </g>`
}

export function frame(w,h,r=20) {
  return `<rect width="${w}" height="${h}" rx="${r}" fill="url(#case)" stroke="var(--line)" stroke-opacity=".64" stroke-width="1.5"/>`
}

export function badge(shape,color,x,y,size) {
  return group(x,y,`<g transform="scale(${size/48})" style="--symbol:${color}" stroke-width="2">
    <rect width="48" height="48" rx="15" fill="${color}" fill-opacity=".11"/>
    ${icon(shape,9,9,30,'symbol')}
  </g>`)
}
