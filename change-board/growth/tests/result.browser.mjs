// 결과 화면을 진짜 브라우저로 보는 시험 — 히트맵이 실제로 누른 자리에 겹치는지, 넓은 창과 휴대폰에서 읽히는지.
//   PW=<…/node_modules/playwright/index.mjs> node change-board/growth/tests/result.browser.mjs [chromium firefox] [--shots <폴더>]
// 학습용 서비스를 임시 폴더에 복사해 켜고, 직접 방문해 누른 뒤, 그 기록으로 만든 결과 화면을 연다.
import assert from 'node:assert/strict'
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createServer as createHttp } from 'node:http'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { playwrightPath } from '../../dashboard/tools/deps.mjs'
import { createCollector } from '../collector.mjs'
import { makePractice } from '../practice.mjs'
import { buildReport } from '../report.mjs'
import { readScreens } from '../screens.mjs'
import { openStore } from '../store.mjs'
import { CONTRACTS, GROWTH, plan } from './helpers.mjs'

const playwright = await import(pathToFileURL(playwrightPath()).href)
const args = process.argv.slice(2), shots = args.includes('--shots') ? args[args.indexOf('--shots') + 1] : null
const names = args.filter((a) => ['chromium', 'firefox'].includes(a))
const room = mkdtempSync(join(tmpdir(), 'growth-result-')), PAGE = readFileSync(join(GROWTH, '../loop/page.html'), 'utf8')
if (shots) mkdirSync(shots, { recursive: true })

// 학습용 서비스와 수집기
cpSync(join(CONTRACTS, '../service'), join(room, 'service'), { recursive: true })
for (const f of ['growth.js', 'growth.css']) cpSync(join(GROWTH, 'web', f), join(room, 'service/public', f))
const { start } = await import(pathToFileURL(join(room, 'service/server.mjs')).href)
const free = () => new Promise((ok) => { const s = createServer().listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)) }) })
const port = await free(), origin = `http://127.0.0.1:${port}`
const gather = createCollector({ state: room, apps: { service: { plan: () => plan(), origins: [origin] } } })
await new Promise((ok) => gather.listen(0, '127.0.0.1', ok))
const service = await start({ port, dir: join(room, 'data'), growthTo: `http://127.0.0.1:${gather.address().port}` })
const screens = await readScreens(plan(), origin)

const reportOf = (source, entries, its = plan()) => buildReport({ plan: its, source, entries, dropped: { unknownName: 0, tooMany: 0 }, oldest: null, full: true })
function page(name, report, more = {}) {
  const steps = ['기능 만들기', '홍보', '사용자 반응 분석', '개선안 승인', '개선 효과 측정'].map((n) => ({ name: n, state: 'wait', text: '아직 없어요' }))
  const file = join(room, name + '.html')
  writeFileSync(file, PAGE.replace('/*LOOP_DATA*/', () => JSON.stringify({ title: '물당번 함께 · 사용자 반응 분석 결과', made: '2027-01-02 10:00', report, screens, steps, proposals: [], compare: [], decided: {}, ...more }).replaceAll('<', '\\u003c')))
  return pathToFileURL(file).href
}
const { days } = makePractice({ plan: plan(), people: 2400, seed: 7, from: '2026-12-19', days: 14 })
const entriesOf = ({ days }) => [...days].flatMap(([day, rows]) => rows.map((row) => ({ day, row })))
const practice = reportOf('practice', entriesOf({ days }))

async function run(name) {
  const browser = await playwright[name].launch(), errors = [], asked = []
  const open = async (url, options) => {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, ...options }), p = await context.newPage()
    p.on('pageerror', (e) => errors.push(e.message)); p.on('console', (m) => m.type() === 'error' && errors.push(m.text()))
    await p.goto(url)
    return p
  }
  const result = async (url, options) => { // 결과 화면은 바깥으로 아무것도 묻지 않아야 한다
    const p = await open('about:blank', options)
    p.on('request', (r) => /^https?:/.test(r.url()) && asked.push(r.url()))
    await p.goto(url); await p.waitForTimeout(700)
    return p
  }
  const pick = async (p, text) => { await p.locator('#what .tabs button', { hasText: text }).click(); await p.waitForTimeout(500) }
  /** 그림에서 그 이름이 붙은 것의 자리와, 그 안에서 가장 붉은 점(그것 안의 몇 %인지) */
  const hottest = (p, id) => p.evaluate((id) => {
    const canvas = document.querySelector('#what canvas'), stage = canvas.parentElement, r = stage.querySelector('iframe').contentDocument.querySelector(`[data-growth="${id}"]`).getBoundingClientRect()
    const k = canvas.width / parseFloat(stage.style.width), { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height)
    let best = { a: 0 }
    for (let y = Math.max(0, Math.floor(r.top * k)); y < r.bottom * k; y++) for (let x = Math.max(0, Math.floor(r.left * k)); x < r.right * k; x++) { const a = data[(y * canvas.width + x) * 4 + 3]; if (a > best.a) best = { a, x: (x + .5) / k, y: (y + .5) / k } }
    return { ...best, across: (best.x - r.left) / r.width, down: (best.y - r.top) / r.height, width: r.width, height: r.height }
  }, id)
  const fits = async (p, text) => { const [inside, screen] = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]); assert.ok(inside <= screen, `${text}: 옆으로 넘침 ${inside} > ${screen}`) }

  // ── 1. 실제로 누른 자리에 겹친다 ── 결과 화면의 바탕(1280)과 다른 너비의 창에서 누른다
  const WHERE = [['home-roster', .2, .3], ['home-start', .7, .5]]
  for (const [width, mobile] of [[1600, false], [412, true]]) {
    const p = await open(origin + '/', { viewport: { width, height: 900 } })
    await p.getByRole('button', { name: '모아도 좋아요' }).click()
    await p.waitForTimeout(600)
    for (const [id, x, y] of WHERE) {
      const at = p.locator(`[data-growth="${id}"]`), box = await at.boundingBox()
      await at.click({ position: { x: box.width * x, y: box.height * y } })
    }
    await p.waitForURL(/signup/); await p.context().close(); await new Promise((ok) => setTimeout(ok, 300))
    const entries = openStore(room, 'service', 'real').read(), real = await result(page('real', reportOf('real', entries)))
    await pick(real, mobile ? '휴대폰' : '컴퓨터')
    for (const [id, x, y] of WHERE) { // 기록은 40픽셀 칸이라 그만큼까지 어긋날 수 있다
      const hot = await hottest(real, id)
      assert.ok(hot.a > 60 && Math.abs(hot.across - x) * hot.width <= 42 && Math.abs(hot.down - y) * hot.height <= 42, `${width} ${id}: 누른 곳 ${x},${y} 그린 곳 ${hot.across?.toFixed(2)},${hot.down?.toFixed(2)}`)
    }
    await real.context().close()
  }
  console.log('  맞음 누른 자리가 실제 화면의 그 자리에 겹친다(1600 · 412 창에서 누름)')

  // ── 2. 연습용 2,400명 ── 가장 붉은 곳은 가장 많이 누른 단추 위이고, 어느 너비에서도 넘치지 않는다
  for (const [width, scheme] of [[1280, 'light'], [390, 'light'], [390, 'dark'], [1280, 'dark']]) {
    const p = await result(page('practice', practice), { viewport: { width, height: 900 }, colorScheme: scheme })
    await fits(p, `연습용 ${width}`)
    const [start, steps] = [await hottest(p, 'home-start'), await hottest(p, 'home-steps')]
    assert.ok(start.a > steps.a, '가장 많이 누른 단추가 가장 진하다')
    assert.deepEqual(await p.locator('h2.ask').evaluateAll((all) => all.map((h) => parseInt(h.innerText))), [1, 2, 3, 4, 5])
    assert.ok(await p.evaluate(() => { const edge = document.querySelector('#what .sheet').getBoundingClientRect().left; return [...document.querySelectorAll('#what .mark b')].every((b) => b.getBoundingClientRect().left >= edge) }), `${width}: 번호가 잘리지 않는다`)
    if (shots) await p.screenshot({ path: join(shots, `result-${width}-${scheme}.png`), fullPage: true })
    await pick(p, '가입 화면'); await fits(p, `가입 화면 ${width}`)
    assert.match(await p.locator('#what').innerText(), /기존 화면\(A\)을 본 사람의 기록만/)
    assert.equal(await p.locator('#what .ranks li', { hasText: '다음' }).count(), 0) // B 에만 있는 단추는 A 의 그림에 없다
    if (shots) await p.locator('#what').screenshot({ path: join(shots, `signup-${width}-${scheme}.png`) })
    await pick(p, '첫 화면'); await pick(p, '내려 봤나')
    const [listed, drawn] = await p.evaluate(() => { // 목록의 비율은 그림에서 그 단추보다 위에 있는 마지막 선의 비율과 같다
      const stage = document.querySelector('#what .stage'), r = stage.querySelector('iframe').contentDocument.querySelector('[data-growth="home-start-end"]').getBoundingClientRect()
      const above = [...stage.querySelectorAll('.band')].filter((b) => parseFloat(b.style.top) <= r.top + r.height / 2).at(-1)
      return [document.querySelector('#what [data-on="home-start-end"] b').innerText, above?.innerText ?? '100%'].map((t) => parseFloat(t.match(/[\d.]+/)[0]))
    })
    assert.ok(Math.abs(listed - drawn) < 5, `내려 본 비율: 목록 ${listed} 그림 ${drawn}`)
    if (shots) await p.locator('#what').screenshot({ path: join(shots, `scroll-${width}-${scheme}.png`) })
    await pick(p, '당번표'); assert.match(await p.locator('#what').innerText(), /그림으로 보여 드리지 못해요/)
    await p.locator('.worst button').click(); await p.waitForTimeout(300)
    assert.equal(await p.locator('#what .tabs [aria-pressed=true]').first().innerText(), '가입 화면')
    await p.context().close()
  }
  console.log('  맞음 연습용 2,400명 — 1280 · 390 · 밝은 · 어두운 화면')

  // ── 시험을 끝낸 뒤 ── 기록이 모자란 채 끝낸 것과, 결론을 내고 끝낸 것
  const ended = plan(); ended.experiments[0].state = 'stopped'
  const early = entriesOf(makePractice({ plan: plan(), people: 300, seed: 7, from: '2026-12-19', days: 14 }))
  for (const width of [1280, 390]) for (const [title, entries] of [['ended-early', early], ['ended', entriesOf({ days })]]) {
    const p = await result(page(title, reportOf('practice', entries, ended)), { viewport: { width, height: 900 } }), test = p.locator('#test')
    await pick(p, '가입 화면'); await fits(p, `${title} ${width}`)
    assert.match(await p.locator('#what').innerText(), /비교 시험이 끝난 화면이라서/); assert.doesNotMatch(await p.locator('#what').innerText(), /기록만 표시했어요/)
    assert.match(await test.innerText(), /지금은 끝났어요/)
    assert.doesNotMatch(await p.locator('.glance').innerText(), /새 화면|더 모인 뒤/) // 끝낸 시험을 다시 정하라고 하지 않는다
    if (title === 'ended') assert.match(await test.innerText(), /100명당 약 \d+명 더/)
    else { assert.match(await test.innerText(), /결론을 내지 않고 끝낸 시험[\s\S]*판단 기준에 못 미쳐요/); assert.doesNotMatch(await test.innerText(), /아직 모름|더 필요|모이면|%/) }
    if (shots) { await test.screenshot({ path: join(shots, `${title}-${width}.png`) }); await p.locator('#what').screenshot({ path: join(shots, `${title}-signup-${width}.png`) }) }
    await p.context().close()
  }
  console.log('  맞음 끝낸 시험 — 끝났다는 것과 결론을 내지 않은 이유, 나누지 않은 누른 자리')

  // ── 3. 기록이 없거나 다른 도구가 낸 보고서 ──
  const few = JSON.parse(readFileSync(join(CONTRACTS, 'examples/growth-report-few.json'), 'utf8')), example = JSON.parse(readFileSync(join(CONTRACTS, 'examples/growth-report.json'), 'utf8'))
  for (const [title, report, want] of [['empty', reportOf('real', []), /아직 알 수 없어요/], ['few', few, /아직 알 수 없어요/], ['example', example, /가입 화면/]]) {
    const p = await result(page(title, report, { screens: {} }), { viewport: { width: 390, height: 844 } }), text = await p.locator('#root').innerText()
    assert.match(text, want, title); assert.ok(!/NaN|undefined|null/.test(text), title); await fits(p, title)
    await p.context().close()
  }
  console.log('  맞음 기록이 없을 때 · 적을 때 · 그림에 쓸 것이 없는 보고서')

  // ── 4. 바탕 화면에 무엇이 들어 있든 돌지 않는다 ── 막힌 요청도 도구에는 보이므로, 실제로 닿았는지를 서버에서 센다
  assert.deepEqual(errors, [])
  assert.deepEqual(asked, [])
  const reached = [], outside = createHttp((req, res) => { reached.push(req.url); res.end() })
  await new Promise((ok) => outside.listen(0, '127.0.0.1', ok))
  const there = `http://127.0.0.1:${outside.address().port}`
  await fetch(there + '/alive'); assert.deepEqual(reached.splice(0), ['/alive']) // 세는 서버가 정말 듣고 있다
  const bad = await result(page('bad', practice, { screens: { home: `<a data-growth="home-start" href="${there}/a">x</a><img src="${there}/b"><img src=x onerror="parent.hit=1"><script>parent.hit=1</script><script src="${there}/c"></script><iframe src="${there}/d"></iframe><link rel="stylesheet" href="${there}/e"><style>@import "${there}/f"; a { background:url(${there}/g) }</style>` } }))
  assert.equal(await bad.evaluate(() => window.hit), undefined)
  outside.closeAllConnections(); outside.close()
  assert.deepEqual(reached, [])
  console.log('  맞음 바탕 화면의 스크립트는 돌지 않고, 바깥에 닿은 요청이 없다')
  await browser.close()
}

let bad = 0
for (const name of names.length ? names : ['chromium', 'firefox']) {
  console.log(name)
  try { await run(name) } catch (e) {
    if (/Executable doesn't exist/.test(e.message)) { console.log('  건너뜀: 깔려 있지 않음'); continue }
    bad += 1; console.error('  틀림', e.message)
  }
}
service.closeAllConnections?.(); service.close?.(); gather.closeAllConnections(); gather.close(); rmSync(room, { recursive: true, force: true })
process.exit(bad ? 1 : 0)
