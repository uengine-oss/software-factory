// Renders every ```mermaid block of the given Markdown files with the real Mermaid (v11, as GitHub does) in headless Chromium,
// and reports each block OK or its error. With --png <dir>, writes each rendered diagram as a PNG to look at.
//   node .claude/tools/check_mermaid.mjs [--png <dir>] <file.md>...
// Needs playwright: run from a folder where it is installed (e.g. e2e/), or NODE_PATH=<…>/node_modules. Exit 1 if any block fails or a file has none
// (pass --allow-none to accept files without diagrams).
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'

const args = process.argv.slice(2)
let pngDir = null
let allowNone = false
const files = []
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--png') pngDir = args[++i]
  else if (args[i] === '--allow-none') allowNone = true
  else files.push(args[i])
}
if (!files.length) { console.error('usage: check_mermaid.mjs [--png <dir>] [--allow-none] <file.md>...'); process.exit(2) }

const require = createRequire(path.join(process.cwd(), 'x.js'))
let chromium
for (const base of [process.cwd(), ...(process.env.NODE_PATH || '').split(':').filter(Boolean).map((p) => path.dirname(p))]) {
  try { ({ chromium } = createRequire(path.join(base, 'x.js'))('playwright')); break } catch { /* next */ }
}
if (!chromium) ({ chromium } = require('playwright'))

const blocks = []
for (const f of files) {
  const text = fs.readFileSync(f, 'utf8')
  const re = /^```mermaid[ \t]*\n([\s\S]*?)^```/gm
  let m, n = 0
  while ((m = re.exec(text))) { n++; blocks.push({ file: f, n, line: text.slice(0, m.index).split('\n').length, code: m[1] }) }
  if (!n && !allowNone) blocks.push({ file: f, n: 0, none: true })
}

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1.5 })
await page.setContent('<html><body style="background:#fff"><div id="out"></div></body></html>')
await page.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js' })
await page.evaluate(() => window.mermaid.initialize({ startOnLoad: false, securityLevel: 'strict' }))
if (pngDir) fs.mkdirSync(pngDir, { recursive: true })
let bad = 0
for (const b of blocks) {
  const where = `${b.file}${b.n ? `#${b.n} (line ${b.line})` : ''}`
  if (b.none) { bad++; console.log(`NONE ${where} — no mermaid block`); continue }
  const r = await page.evaluate(async ({ code, id }) => {
    try {
      const type = (await window.mermaid.parse(code)) ? (window.mermaid.detectType ? window.mermaid.detectType(code) : '') : ''
      const { svg } = await window.mermaid.render(id, code)
      document.getElementById('out').innerHTML = svg
      return { ok: true, type }
    } catch (e) { return { ok: false, err: String(e && (e.message || e.str) || e).split('\n').slice(0, 4).join(' | ') } }
  }, { code: b.code, id: `m${blocks.indexOf(b)}` })
  if (!r.ok) { bad++; console.log(`ERR  ${where}: ${r.err}`); continue }
  let shot = ''
  if (pngDir) {
    const name = `${path.basename(b.file, '.md')}-${b.n}.png`
    await page.locator('#out svg').screenshot({ path: path.join(pngDir, name) })
    shot = ` → ${path.join(pngDir, name)}`
  }
  console.log(`OK   ${where} ${r.type || ''}${shot}`)
}
await browser.close()
console.log(`${blocks.length - bad}/${blocks.length} ok`)
process.exit(bad ? 1 : 0)
