import { matches } from './records.mjs'

export async function load(lang, json) {
  const catalog = await json(`data/${lang}.json`)
  return q => matches(catalog, { q }).slice(0, 6).map(row => ({
    url: `docs/${lang}/sources/?group=${row.group}#${row.id}`,
    title: row.id, section: row.title, text: row.scope + ' · ' + row.access,
  }))
}
