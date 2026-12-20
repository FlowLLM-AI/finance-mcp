import {schedule, track, timeLabel, clock} from './timeline.mjs'

const panel = document.querySelector('.ts-explorer')
const form = panel.querySelector('form')
const query = form.querySelector('input')
const selects = [...form.querySelectorAll('select')]
const rows = [...panel.querySelectorAll('details')]
const views = panel.querySelector('.ts-views')
const zh = document.documentElement.lang.startsWith('zh')
let calendar = ''
let groups
if (views) {
  views.hidden = false
  for (const button of views.children) {
    button.onclick = () => {
      panel.classList.toggle('ts-list', button.dataset.view === 'list')
      for (const item of views.children) item.setAttribute('aria-pressed', String(item === button))
    }
  }
}

function renderSchedule([mainland, us, time]) {
  const key = mainland + us
  if (key !== calendar) {
    calendar = key
    groups = schedule(mainland === 'open',us === 'winter')
    panel.querySelector('.ts-window').hidden = mainland !== 'open'
    panel.classList.toggle('ts-closed',mainland !== 'open')
    rows.forEach((row,i) => {
      const points = groups[i][2]
      row.querySelector('.ts-track').innerHTML = track(points)
      row.querySelector('.ts-times').textContent = timeLabel(points,zh)
      row.classList.toggle('ts-inactive',!points.length)
    })
  }
  const [hours, minutes] = time.split(':').map(Number)
  if (time) panel.style.setProperty('--selected', (hours * 60 + minutes) / 14.4 + '%')
  else panel.style.removeProperty('--selected')
}

function update() {
  const term = query.value.trim().toLowerCase()
  const values = selects.map(s=>s.value)
  if (views) renderSchedule(values)
  let visible = 0
  rows.forEach((row,i)=>{
    let match = row.dataset.search.includes(term)
    if (views) {
      match &&= !values[2] || groups[i][2].some(t=>clock(t) === values[2])
    } else {
      match &&= values.every(value => !value || row.dataset.filters.split(' ').includes(value))
    }
    row.hidden = !match
    if (match) visible++
  })
  panel.querySelector('output').value = visible + ' / ' + rows.length
  panel.querySelector('.ts-empty').hidden = visible > 0
}
function reveal() {
  const row = document.getElementById(location.hash.slice(1))
  if (row?.matches('.ts-entry')) {
    if (row.hidden) {
      form.reset()
      update()
    }
    row.open = true
    row.scrollIntoView({block:'center'})
  }
}
form.hidden = false
form.onsubmit = event => event.preventDefault()
form.oninput = update
form.onreset = () => requestAnimationFrame(update)
query.value = new URLSearchParams(location.search).get('api') || ''
window.addEventListener('hashchange', reveal)
update()
reveal()
