import assert from 'node:assert/strict'
import test from 'node:test'
import { publishCases, readCases } from '../pitfalls.mjs'

function note(id, apis = ['daily']) {
  return `<h3 id="${id.toLowerCase()}">${id} 核对日期</h3>
    <p>${apis.map(api => '<code>' + api + '</code>').join(' · ')}</p>
    <p>休市日收到公告。</p><p><strong>核对</strong> 先看交易日历。</p>`
}

test('case IDs stay contiguous across categories regardless of display order', () => {
  const article = note('T02') + '<h2>其他</h2>' + note('T01')
  assert.deepEqual(readCases(article).map(c => c.code), ['T02', 'T01'])
  assert.throws(() => readCases(note('T01') + note('T01')), /repeated/)
  assert.throws(() => readCases(note('T01') + note('T03')), /Missing case T02/)
  for (const id of ['T00', 'T1', 'T001']) assert.throws(() => readCases(note(id)), /Invalid/)
  const hundred = Array.from({length:100}, (_,i) => note('T' + String(i+1).padStart(2, '0')))
  assert.equal(readCases(hundred.join('')).at(-1).code, 'T100')
})

test('each case needs API names, evidence and its own check or action', () => {
  const valid = note('T01')
  for (const apis of [[], ['daily','daily']]) assert.throws(() => readCases(note('T01', apis)), /API list/)
  for (const bad of [
    valid.replace('<p>休市日收到公告。</p>', ''),
    valid.replace('先看交易日历。', ''),
    valid.split('<strong>')[0] + '</p><h2>其他</h2><p><strong>处理</strong> 另查。</p>',
  ]) assert.throws(() => readCases(bad + note('T02')), /observation or action for T01/)
})

test('unknown APIs and hand-written English case lists cannot be published', () => {
  const key = 'tushare/pitfalls.md'
  const source = {key, lang:'zh', catalog:[], article:note('T01', ['unknown'])}
  const index = {key, lang:'en', toc:[], catalog:[]}
  assert.throws(() => publishCases([source,index]), /Unknown API unknown in T01/)
  index.toc.push({tag:'h3'})
  assert.throws(() => publishCases([source,index]), /Chinese only/)
})
