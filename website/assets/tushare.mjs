import {schedule, track, timeLabel, dayPosition} from './timeline.mjs'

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
  panel.classList.toggle('ts-selected', !!time)
  if (!time) return null
  const [hours, minutes] = time.split(':').map(Number)
  const selected = hours * 60 + minutes
  panel.style.setProperty('--selected', dayPosition(selected))
  return selected
}

function update() {
  const term = query.value.trim().toLowerCase()
  const values = selects.map(s=>s.value)
  const selected = views ? renderSchedule(values) : null
  let visible = 0
  rows.forEach((row,i)=>{
    let match = row.dataset.search.includes(term)
    if (views) {
      match &&= selected === null || groups[i][2].includes(selected)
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
// A sticky toolbar can be hundreds of rows below the first matching result.
function showFirstRow() {
  if (panel.getBoundingClientRect().top < form.getBoundingClientRect().top) {
    panel.scrollIntoView({block:'start'})
  }
}
form.oninput = () => {
  showFirstRow()
  update()
}
form.onreset = () => {
  showFirstRow()
  requestAnimationFrame(update)
}
query.value = new URLSearchParams(location.search).get('api') || ''
window.addEventListener('hashchange', reveal)
update()
reveal()
