// 미리 보기판(build.mjs --preview)을 헤드리스 크로미움으로 찍는다 — 실제 스냅숏으로 화면을 한 번 보는 용도. 사진에는 실제 데이터가 담기므로
// 출력 폴더는 저장소 밖(임시 폴더)에 두고 공개하지 않는다.
//   node dashboard/tools/shoot.mjs <미리 보기 폴더> <사진 폴더>
// (PW=…/playwright/index.mjs · MERMAID_JS=…/mermaid@11.12.2/dist/mermaid.min.js — Mermaid 는 고정 판 주소를 이 맥의 같은 파일로 답한다)
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { playwrightPath, mermaidPath } from './deps.mjs'

const [DIR, OUT] = process.argv.slice(2)
if (!DIR || !OUT) { console.error('usage: node dashboard/tools/shoot.mjs <preview-dir> <shots-dir>'); process.exit(2) }
const PW = playwrightPath()
const MERMAID_JS = mermaidPath()
const MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js'
const { chromium } = await import(PW)
fs.mkdirSync(OUT, { recursive: true })
const url = pathToFileURL(path.join(DIR, 'index.html')).href
const browser = await chromium.launch()
const problems = []
const notes = []
async function open(tag, opt, q = '') {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, ...opt })
  if (MERMAID_JS && fs.existsSync(MERMAID_JS)) await ctx.route(MERMAID_URL, (r) => r.fulfill({ status: 200, headers: { 'content-type': 'application/javascript', 'access-control-allow-origin': '*' }, body: fs.readFileSync(MERMAID_JS) }))
  const p = await ctx.newPage()
  p.on('pageerror', (e) => problems.push(`[${tag}] pageerror: ${e.message}`))
  p.on('console', (m) => { if (m.type() === 'error' && !/ERR_|i\.ytimg/.test(m.text())) problems.push(`[${tag}] console: ${m.text()}`) })
  await p.goto(url + q)
  await p.waitForFunction(() => window.__cb && window.__cb.state.readOk)
  await p.waitForTimeout(300)
  const over = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  if (over > 0) problems.push(`[${tag}] horizontal overflow ${over}px`)
  return { ctx, p }
}
const shot = (p, n, full) => p.screenshot({ path: path.join(OUT, n), fullPage: !!full })
// 그림이 있는 문서를 가진 change 하나(검수 대기 먼저)
const data = (() => { const t = fs.readFileSync(path.join(DIR, 'preview-data.js'), 'utf8'); return JSON.parse(t.slice(t.indexOf('=') + 1).trim().replace(/;$/, '')) })()
const order = ['검수 대기', '병합 실패', '작업 중', '스펙 반영 대기', '종료', '버림']
const pick = data.snapshot.changes.slice().sort((a, b) => order.indexOf(a.stage) - order.indexOf(b.stage))
  .find((c) => (data.docs[c.key] || []).some((d) => d.doc === 'design' && /```mermaid/.test(d.body))) ||
  data.snapshot.changes.find((c) => (data.docs[c.key] || []).length)
notes.push(`change ${data.snapshot.changes.length}개 · 문서 있는 change ${Object.keys(data.docs).length}개 · 자세히 보기로 고른 것: ${pick ? pick.key : '없음'}`)

for (const scheme of ['light', 'dark']) {
  const { ctx, p } = await open('desktop-' + scheme, { colorScheme: scheme })
  await shot(p, `real-board-1280-${scheme}.png`)
  if (scheme === 'light') await shot(p, 'real-board-1280-light-full.png', true)
  if (pick) {
    await p.locator(`.kc[data-key="${pick.key}"]`).first().click().catch(async () => { await p.evaluate((k) => window.__cb.open(k), pick.key) })
    await p.locator('#drawer .tab').first().waitFor()
    await p.waitForTimeout(400) // (서랍이 미끄러져 들어오는 동안)
    await shot(p, `real-detail-1280-${scheme}.png`)
    const design = p.locator('#drawer .tab', { hasText: 'design' })
    if (await design.count()) {
      await design.click()
      await p.waitForFunction(() => [...document.querySelectorAll('#drawer .mmd')].every((n) => /done|bad/.test(n.getAttribute('data-state'))), null, { timeout: 30000 }).catch(() => problems.push(`[${scheme}] Mermaid 가 30초 안에 끝나지 않음`))
      const st = await p.$$eval('#drawer .mmd', (n) => n.map((x) => x.getAttribute('data-state')))
      notes.push(`[${scheme}] design 그림 ${st.length}개: ${st.join(', ') || '없음'}`)
      await p.locator('#drawerBody').evaluate((b) => { const m = b.querySelector('.mmd') || b.querySelector('.docs'); b.scrollTop = m.offsetTop - 80 })
      await shot(p, `real-detail-design-1280-${scheme}.png`)
      // 줄여 보인 그림 가운데 마지막 것(긴 시퀀스일 때가 많다)을 「크게 보기」
      const zoom = p.locator('#drawer .mmd-zoom')
      notes.push(`[${scheme}] 「크게 보기」 단추 ${await zoom.count()}개`)
      if (await zoom.count()) {
        await zoom.last().click()
        await p.locator('#drawerBody').evaluate((b) => { const m = [...b.querySelectorAll('.mmd-bar')].pop(); b.scrollTop = m.offsetTop - 60 })
        await shot(p, `real-detail-zoom-1280-${scheme}.png`)
      }
    }
  }
  await ctx.close()
}
// 출처 · 산출물 링크를 볼 change(KEY=<약칭>/… 로 고름 — 없으면 첨부가 있는 첫 change)
{
  const want = process.env.KEY || (data.snapshot.changes.find((c) => /첨부/.test(c.request || '')) || {}).key
  if (want) {
    const { ctx, p } = await open('links', { colorScheme: 'light' })
    await p.evaluate((k) => window.__cb.open(k), want)
    await p.locator('#drawer .prov').waitFor()
    await p.waitForFunction(() => !/문서를 읽는 중/.test(document.querySelector('#drawer .prov').textContent))
    await p.waitForTimeout(400)
    const kinds = await p.$$eval('#drawer .prov-link', (n) => n.map((x) => x.dataset.prov + ':' + x.querySelector('.prov-label').textContent))
    notes.push(`출처 링크(${want}): ${kinds.join(' · ') || '없음'}`)
    await p.locator('#drawerBody').evaluate((b) => { const t = b.querySelector('.prov').previousElementSibling; b.scrollTop = t.offsetTop - 12 })
    await shot(p, 'real-detail-links-1280-light.png')
    await p.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 200 })
    await shot(p, 'real-detail-acts-1280-light.png')
    await ctx.close()
  }
}
{
  const { ctx, p } = await open('list', { colorScheme: 'light' }, '?view=list')
  await shot(p, 'real-list-1280-light.png')
  await ctx.close()
}
for (const scheme of ['light', 'dark']) {
  const { ctx, p } = await open('phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme })
  await shot(p, `real-phone-board-${scheme}.png`)
  if (pick) {
    await p.evaluate((k) => window.__cb.open(k), pick.key)
    await p.locator('#drawer .tab').first().waitFor()
    await p.waitForTimeout(400)
    await shot(p, `real-phone-detail-${scheme}.png`)
  }
  await ctx.close()
}
await browser.close()
console.log(notes.join('\n'))
console.log(problems.length ? 'PROBLEMS:\n' + problems.join('\n') : 'no page errors, no horizontal overflow')
console.log('shots → ' + OUT)
