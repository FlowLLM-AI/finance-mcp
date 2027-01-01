import { escape } from '@flowllm-ai/docs'
import { parseFragment } from 'parse5'

const text = node => node.value ?? node.childNodes.map(text).join('')

// Use the actual rendered heading ID and ignore headings inside fenced examples.
export function readCases(article) {
  const blocks = parseFragment(article).childNodes.filter(node => node.tagName)
  const cases = new Map()
  for (let i = 0; i < blocks.length; i++) {
    const heading = blocks[i]
    if (heading.tagName !== 'h3') continue
    const title = text(heading)
    const code = title.match(/^(T(?:0[1-9]|[1-9]\d+))\s+\S/)?.[1]
    const anchor = heading.attrs.find(a => a.name === 'id')?.value
    if (!code || !anchor || cases.has(code)) throw Error('Invalid or repeated case: ' + title)

    const line = blocks[i + 1]
    const apis = line?.childNodes.filter(n => n.tagName === 'code').map(text) ?? []
    if (line?.tagName !== 'p' || !apis.length || new Set(apis).size !== apis.length || text(line) !== apis.join(' · ')) {
      throw Error('Check the API list for ' + code)
    }
    let evidence = false
    let action = false
    for (let j = i + 2; j < blocks.length && !/^h[1-3]$/.test(blocks[j].tagName); j++) {
      const block = blocks[j]
      const first = block.childNodes[0]
      const label = first?.tagName === 'strong' ? text(first) : ''
      if (label === '核对' || label === '处理') {
        action = Boolean(text(block).slice(label.length).trim())
        break
      }
      if (text(block).trim()) evidence = true
    }
    if (!evidence || !action) throw Error('Missing observation or action for ' + code)
    cases.set(code, { code, title, anchor, apis })
  }
  if (!cases.size) throw Error('Missing Tushare cases')
  // Cases are grouped by topic. Their publication numbers stay independent of display order.
  for (let n = 1; n <= cases.size; n++) {
    const id = 'T' + String(n).padStart(2, '0')
    if (!cases.has(id)) throw Error('Missing case ' + id)
  }
  return [...cases.values()]
}

export function publishCases(pages, write) {
  const guides = pages.filter(p => p.key === 'tushare/pitfalls.md')
  const source = guides.find(p => p.lang === 'zh')
  const index = guides.find(p => p.lang === 'en')
  if (!source || !index || index.toc.some(h => h.tag === 'h3')) throw Error('Keep Tushare cases in Chinese only')
  const cases = readCases(source.article)
  for (const page of guides) {
    const rows = new Map(page.catalog.filter(r => r.group === 'tushare').map(r => [r.id, r]))
    for (const { code, title, anchor, apis } of cases) {
      const url = (page === source ? '' : '../zh/') + 'tushare/pitfalls/#' + anchor
      for (const api of apis) {
        const row = rows.get(api)
        if (!row) throw Error('Unknown API ' + api + ' in ' + code)
        row.cases ??= []
        row.cases.push({ title, url })
        row.tags += ' ' + title
      }
    }
    write('data/' + page.lang + '.json', JSON.stringify(page.catalog))
  }

  // English navigation and search point to a generated list, never a second copy of the notes.
  const links = cases.map(({ code, title, anchor, apis }) => {
    const id = code.toLowerCase()
    index.search.push({ title: index.title, section: title, url: index.url + '#' + id, text: apis.join(' ') })
    const href = index.root + source.url + '#' + anchor
    return `<li id="${id}"><a href="${escape(href)}">${escape(title)}</a></li>`
  })
  index.article += '<ul lang="zh-CN">' + links.join('') + '</ul>'
}
