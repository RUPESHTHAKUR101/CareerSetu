// Fails if as.json and en.json do not have exactly the same keys (no untranslated UI string).
import { readFileSync } from 'node:fs'
const load = (f) => JSON.parse(readFileSync(new URL(`../src/locales/${f}`, import.meta.url), 'utf8'))
const keys = (o, p = '') => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' ? keys(v, `${p}${k}.`) : [`${p}${k}`]))
const as = new Set(keys(load('as.json'))), en = new Set(keys(load('en.json')))
const missingAs = [...en].filter((k) => !as.has(k)), missingEn = [...as].filter((k) => !en.has(k))
if (missingAs.length || missingEn.length) {
  console.error('missing in as.json:', missingAs, '\nmissing in en.json:', missingEn)
  process.exit(1)
}
console.log(`i18n OK: ${en.size} keys in both languages`)
