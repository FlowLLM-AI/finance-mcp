import { translate } from './site.js'

for (const section of document.querySelectorAll('.lessons, #examples, .schedule, #replay, .install')) {
  const buttons = section.querySelectorAll('[data-route]')
  const panels = section.querySelectorAll('[data-panel]')
  for (const button of buttons) button.onclick = () => {
    const cutoff = section.querySelector('[data-cutoff]')
    if (cutoff) cutoff.textContent = button.textContent
    for (const item of buttons) item.setAttribute('aria-pressed', String(item===button))
    for (const panel of panels) panel.hidden = panel.dataset.panel !== button.dataset.route
  }
}

const motion = document.querySelector('#motion')
motion.onclick = () => {
  const paused = motion.getAttribute('aria-pressed') !== 'true'
  motion.setAttribute('aria-pressed', String(paused))
  motion.textContent = paused ? translate('Play animation','播放动画') : translate('Pause animation','暂停动画')
  for (const image of document.querySelectorAll('.flow img, .flow source')) {
    const key = image.tagName === 'IMG' ? 'src' : 'srcset'
    image[key] = image[key].replace(/(-still)?\.svg$/, paused ? '-still.svg' : '.svg')
  }
}

// Expand the secondary interface examples for direct links from the README.
function revealExamples() {
  if (location.hash === '#examples') document.getElementById('examples').open = true
}
addEventListener('hashchange',revealExamples)
revealExamples()
