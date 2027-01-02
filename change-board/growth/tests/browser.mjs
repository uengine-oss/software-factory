// 진짜 브라우저로 보는 시험 — 네트워크 기록과 저장소를 직접 들여다본다.
//   PW=<…/node_modules/playwright/index.mjs> node change-board/growth/tests/browser.mjs [chromium firefox webkit] [--shots <폴더>]
// Playwright 는 대시보드 시험과 같은 것을 쓴다(change-board/dashboard/tools/deps.mjs). 이 도구가 쓰는 패키지는 아니다.
// 시험용 페이지는 온라인 서비스와 같은 보안 머리말을 보낸다. 거기서 막히는 것이 있으면 여기서 드러나게.
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { playwrightPath } from '../../dashboard/tools/deps.mjs'
import { createCollector } from '../collector.mjs'
import { buildReport } from '../report.mjs'
import { openStore } from '../store.mjs'
import { GROWTH, checkContract, everything, plan } from './helpers.mjs'

const playwright = await import(pathToFileURL(playwrightPath()).href)
const args = process.argv.slice(2), shots = args.includes('--shots') ? args[args.indexOf('--shots') + 1] : null
const names = args.filter((a) => ['chromium', 'firefox', 'webkit'].includes(a))
const SECRET = ['SECRET-MAIL@localhost', 'SECRET-PASSWORD-1', 'SECRET-MEMO']
const WAIT = 5600 // 모은 것을 보내는 사이(5초)보다 길게

const listen = (server, port = 0) => new Promise((ok) => server.listen(port, '127.0.0.1', () => ok(server.address().port)))
const close = (server) => new Promise((ok) => { server.close(ok); server.closeAllConnections() })

// 첫 화면 · 가입 화면 · 쪽을 새로 열지 않는 화면
const APP = `
const draw = () => { document.body.dataset.variant = window.growth?.variant('signup-steps') ?? 'A' }
if (document.querySelector('form')) {
  draw()
  document.querySelector('form').addEventListener('submit', (e) => { e.preventDefault(); document.querySelector('ul').append(Object.assign(document.createElement('li'), { textContent: memo.value })); growth.goal('signup-done') })
}
document.getElementById('spa')?.addEventListener('click', () => { history.pushState({}, '', '/board'); document.querySelector('meta[name=growth]').dataset.page = 'board'; growth.init() })
document.getElementById('lost')?.addEventListener('click', () => { history.pushState({}, '', '/lost'); document.querySelector('meta[name=growth]').dataset.page = 'other'; growth.init(); growth.goal('signup-done') })`
const BODY = {
  '/': `<h1>첫 화면</h1><a href="/signup" data-growth="home-start">시작</a> <button id="spa">당번표로</button> <button id="lost">재지 않는 화면으로</button><figure data-growth="home-roster" style="width:600px;max-width:80%;height:300px;background:#eee">표</figure><section data-growth="home-steps" style="height:1600px">차례</section>`,
  '/signup': `<h1>가입</h1><form><input id="email" type="email"><input id="pw" type="password"><textarea id="memo"></textarea><button data-growth="signup-submit">모둠 만들기</button></form><ul></ul>`,
}

async function bench() {
  const state = mkdtempSync(join(tmpdir(), 'growth-browser-')), heard = []
  let to = '', port, server
  const pages = createServer((req, res) => {
    const url = new URL(req.url, 'http://x'), file = { '/growth.js': 'web/growth.js', '/growth.css': 'web/growth.css' }[url.pathname]
    const head = { 'content-security-policy': `default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' ${to}`, 'referrer-policy': 'same-origin', 'set-cookie': 'session=SECRET-COOKIE; HttpOnly; SameSite=Lax; Path=/' }
    if (file) return res.writeHead(200, { 'content-type': file.endsWith('js') ? 'text/javascript' : 'text/css' }).end(readFileSync(join(GROWTH, file)))
    if (url.pathname === '/app.js') return res.writeHead(200, { 'content-type': 'text/javascript' }).end(APP)
    if (!BODY[url.pathname]) return res.writeHead(404).end()
    res.writeHead(200, { ...head, 'content-type': 'text/html; charset=utf-8' })
    res.end(`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>시험</title>
<meta name="growth" data-app="service" data-to="${url.searchParams.has('off') ? '' : to}" data-page="${url.pathname === '/' ? 'home' : 'signup'}" data-experiments="signup-steps">
<link rel="stylesheet" href="/growth.css"><script src="/growth.js" defer></script><script src="/app.js" defer></script>
<body>${BODY[url.pathname]}<footer><button data-growth-settings hidden>내 기록 설정</button></footer></body></html>`)
  })
  const origin = `http://127.0.0.1:${await listen(pages)}`
  const up = async () => {
    server = createCollector({ state, apps: { service: { plan: () => plan(), origins: [origin] } } })
    server.prependListener('request', (req) => { const parts = []; req.on('data', (p) => parts.push(p)); req.on('end', () => heard.push({ headers: req.headers, body: Buffer.concat(parts).toString() })) })
    port = await listen(server, port); to = `http://127.0.0.1:${port}`
  }
  await up()
  return { state, origin, heard, up, down: () => close(server), get to() { return to }, store: openStore(state, 'service', 'real'), end: async () => { await close(server).catch(() => {}); await close(pages); rmSync(state, { recursive: true, force: true }) } }
}

async function run(name) {
  const gpc = name === 'firefox' ? { firefoxUserPrefs: { 'privacy.globalprivacycontrol.enabled': true, 'privacy.globalprivacycontrol.functionality.enabled': true } } : {}
  const browser = await playwright[name].launch(), b = await bench(), contexts = []
  const errors = [], strays = []
  // 창 하나와, 그 창이 수집기로 보낸 요청의 기록. 쪽을 떠나며 보낸 것은 브라우저 기록에 빠질 수 있어서 받은 쪽(b.heard)도 함께 본다
  async function visitor({ from = browser, before, ...options } = {}) {
    const context = await from.newContext({ viewport: { width: 1280, height: 800 }, ...options }), sent = []
    contexts.push(context)
    context.on('request', (r) => { if (r.url().startsWith(b.to)) sent.push(r); else if (!r.url().startsWith(b.origin + '/')) strays.push(r.url()) })
    if (before) await context.addInitScript(before)
    const page = await context.newPage()
    page.on('pageerror', (e) => errors.push(String(e)))
    return { context, page, sent, kept: () => page.evaluate(() => ({ ...localStorage })) }
  }
  const use = async (page) => { await page.mouse.move(300, 200, { steps: 8 }); await page.mouse.move(700, 400, { steps: 8 }); await page.mouse.wheel(0, 500); await page.mouse.click(500, 250) }
  const fill = async (page) => { await page.fill('#email', SECRET[0]); await page.fill('#pw', SECRET[1]); await page.fill('#memo', SECRET[2]); await page.click('form button') }
  const dialog = (page) => page.locator('.growth-consent')
  const yes = (page) => page.getByRole('button', { name: '살펴봐도 좋아요' }).click(), no = (page) => page.getByRole('button', { name: '모으지 마세요' }).click()
  const until = async (ok, why) => { for (let i = 0; i < 80; i++) { if (await ok()) return; await new Promise((r) => setTimeout(r, 50)) } assert.fail('기다렸지만 되지 않음: ' + why) }
  const rows = () => b.store.read().map((e) => e.row)
  let passed = 0, failed = 0
  const check = async (title, fn) => { try { await fn(); passed += 1; console.log(`  맞음  ${title}`) } catch (e) { failed += 1; console.log(`  틀림  ${title}\n        ${String(e.stack).split('\n').slice(0, 6).join('\n        ')}`) } }

  console.log(`${name} ${browser.version()}`)
  const noisy = name === 'firefox' ? await playwright.firefox.launch(gpc) : browser

  await check('답하지 않음 · 거절 · GPC · 주소 비움: 보낸 요청 0, 번호 없음, 늘 A, 기능은 그대로', async () => {
    const quiet = await visitor(), refused = await visitor(), stopped = await visitor({ from: noisy, before: name === 'firefox' ? undefined : () => Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', { get: () => true }) })
    const off = await visitor({ before: () => { localStorage.setItem('growth-consent', 'yes'); localStorage.setItem('growth-visitor', '00000000-0000-4000-8000-000000000001') } })
    const all = [quiet, refused, stopped, off]
    for (const v of all) await v.page.goto(b.origin + '/' + (v === off ? '?off' : ''))
    assert.equal(await stopped.page.evaluate(() => navigator.globalPrivacyControl), true)
    assert.deepEqual(await Promise.all(all.map((v) => dialog(v.page).count())), [1, 1, 0, 0])
    assert.deepEqual(await Promise.all(all.map((v) => v.page.evaluate(() => growth.init()))), ['ask', 'ask', 'off', 'off'])
    await no(refused.page)
    for (const v of all) await use(v.page)
    for (const v of all) { await v.page.goto(b.origin + '/signup' + (v === off ? '?off' : '')); assert.equal(await v.page.evaluate(() => document.body.dataset.variant), 'A'); await fill(v.page); assert.equal(await v.page.locator('form + ul li').textContent(), SECRET[2]) }
    await quiet.page.waitForTimeout(WAIT)
    assert.deepEqual(await Promise.all(all.map((v) => v.kept()).slice(0, 3)), [{}, { 'growth-consent': 'no' }, {}])
    for (const v of all) await v.page.close()
    await new Promise((r) => setTimeout(r, 300))
    assert.deepEqual(all.map((v) => v.sent.length), [0, 0, 0, 0])
    assert.equal(b.heard.length, 0)
    assert.equal(everything(b.state), '')
  })

  await check('두 단추는 크기와 세기가 같고, 좁은 화면에서도 창 안에 있다', async () => {
    for (const width of [390, 1280]) {
      const v = await visitor({ viewport: { width, height: 760 } })
      await v.page.goto(b.origin + '/')
      const look = await dialog(v.page).evaluate((box) => [...box.querySelectorAll('.growth-choices button')].map((x) => { const r = x.getBoundingClientRect(), s = getComputedStyle(x); return [Math.round(r.width), Math.round(r.height), s.color, s.backgroundColor, s.borderColor, s.fontWeight, s.fontSize].join() }))
      assert.equal(look.length, 2); assert.equal(look[0], look[1])
      const r = await dialog(v.page).boundingBox()
      assert.ok(r.x >= 0 && r.x + r.width <= width && r.y >= 0 && r.y + r.height <= 760)
      assert.ok(await v.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      if (shots) { mkdirSync(shots, { recursive: true }); await v.page.screenshot({ path: join(shots, `${name}-${width}.png`) }) }
    }
  })

  const friend = await visitor()
  await check('동의하면 이름과 숫자만 보내고, 입력한 글 · 쿠키 · 주소는 어디에도 없다', async () => {
    const { page, sent, kept } = friend
    await page.goto(b.origin + '/?from=site-blog.3')
    assert.equal(sent.length, 0)
    await yes(page)
    await use(page)
    await page.mouse.wheel(0, -2000); await page.waitForTimeout(200)
    await page.click('[data-growth=home-roster]')
    await page.click('[data-growth=home-start]')
    await page.waitForURL('**/signup')
    await fill(page)
    await page.keyboard.type('SECRET-KEYS')
    const id = (await kept())['growth-visitor'], chosen = await page.evaluate(() => document.body.dataset.variant)
    await page.goto(b.origin + '/')
    await until(() => rows().some((r) => r.type === 'goal'), '목표가 적힘')
    await page.waitForTimeout(500)
    const all = rows(), has = (type, more = {}) => all.some((r) => r.type === type && Object.entries(more).every(([k, v]) => r[k] === v))
    assert.ok(has('scroll', { page: 'home', from: 'site-blog.3' }) && has('click', { target: 'home-roster' }) && has('click', { target: 'home-start' }) && has('click', { page: 'signup', target: 'signup-submit' }))
    assert.ok(has('exposure', { variant: chosen }) && all.some((r) => r.type === 'move' && r.on['home-roster'] > 0))
    assert.ok(all.every((r) => r.visitor === id))
    const dir = mkdtempSync(join(tmpdir(), 'growth-browser-'))
    try { checkContract(dir, 'sent.jsonl', b.heard.flatMap((h) => JSON.parse(h.body))) } finally { rmSync(dir, { recursive: true, force: true }) }
    assert.ok(sent.length > 0 && b.heard.length >= sent.length, `받은 ${b.heard.length} 보낸 ${sent.length}`)
    for (const h of b.heard) { assert.equal(h.headers.cookie, undefined); assert.equal(h.headers.referer, undefined); assert.equal(h.headers.origin, b.origin); assert.match(h.headers['content-type'], /^text\/plain/) }
    const r = buildReport({ plan: plan(), source: 'real', entries: b.store.read(), dropped: b.store.dropped(), oldest: null, full: true })
    const said = everything(b.state) + JSON.stringify(b.heard.map((h) => h.body)) + JSON.stringify(r)
    for (const word of [...SECRET, 'SECRET', '127.0.0.1', 'Mozilla']) assert.ok(!said.includes(word), word)
    assert.deepEqual(r.experiments[0].variants.find((v) => v.id === chosen).done, 1)
    assert.deepEqual(r.dropped, { unknownName: 0, tooMany: 0 })
    assert.equal(r.findings[0].verdict, 'unknown')
    // 지도의 자리가 실제 화면과 맞나
    const box = await page.evaluate(() => { const q = document.querySelector('[data-growth=home-roster]').getBoundingClientRect(); return [Math.floor((q.left - document.documentElement.clientWidth / 2) / 40), Math.floor((q.top + scrollY) / 40), Math.round(q.width / 40), Math.round(q.height / 40)] })
    assert.deepEqual(r.pages[0].maps[0].boxes['home-roster'], box)
    const hit = all.find((x) => x.target === 'home-roster').cell.split(',').map(Number)
    assert.ok(hit[0] >= box[0] && hit[0] <= box[0] + box[2] && hit[1] >= box[1] && hit[1] <= box[1] + box[3])
  })

  await check('다시 와도 같은 안을 보고, 여러 번 와도 한 사람이다', async () => {
    const seen = new Set()
    for (let i = 0; i < 4; i++) { await friend.page.goto(b.origin + '/signup'); seen.add(await friend.page.evaluate(() => document.body.dataset.variant)) }
    assert.equal(seen.size, 1)
    assert.equal(new Set(rows().map((r) => r.visitor)).size, 1)
  })

  await check('쪽을 새로 열지 않는 화면도 init 을 다시 부르면 따로 센다 · 키보드로 누른 자리는 그 단추다', async () => {
    const { page } = friend
    await page.goto(b.origin + '/')
    await page.waitForTimeout(500)
    await page.focus('[data-growth=home-start]')
    await page.evaluate(() => document.querySelector('[data-growth=home-start]').addEventListener('click', (e) => e.preventDefault()))
    const before = rows().filter((r) => r.target === 'home-start').length
    await page.keyboard.press('Enter')
    await page.click('#spa')
    await until(() => rows().some((r) => r.type === 'scroll' && r.page === 'board'), '당번표를 봄')
    const press = rows().filter((r) => r.target === 'home-start')
    const sofar = b.heard.length
    await page.click('#lost') // 누른 것까지는 앞 화면의 것이라 한 번 간다
    await page.mouse.move(300, 300, { steps: 9 }); await page.mouse.click(300, 300); await page.waitForTimeout(600)
    assert.ok(!b.heard.slice(sofar).some((h) => /"other","width"|"goal"/.test(h.body)))
    assert.equal(b.store.dropped().unknownName, 0)
    assert.equal(press.length, before + 1)
    const box = rows().findLast((r) => r.boxes?.['home-start']).boxes['home-start'], [x, y] = press.at(-1).cell.split(',').map(Number)
    assert.ok(x >= box[0] && x <= box[0] + box[2] && y >= box[1] && y <= box[1] + box[3], `${x},${y} ${box}`)
  })

  await check('시험 화면을 연 채로 동의한 사람은 계속 A 이고 세지 않는다', async () => {
    for (let i = 0; i < 4; i++) { // 넷 가운데 몇은 번호로 치면 B 다
      const v = await visitor()
      await v.page.goto(b.origin + '/signup')
      await yes(v.page)
      for (let k = 0; k < 2; k++) { assert.equal(await v.page.evaluate(() => growth.variant('signup-steps')), 'A'); await v.page.goto(b.origin + '/signup') }
      const id = (await v.kept())['growth-visitor']
      await until(() => rows().some((r) => r.visitor === id), '본 것은 적힘')
      await v.page.close()
      assert.ok(!rows().some((r) => r.visitor === id && r.type === 'exposure'))
    }
  })

  await check('그만두면 지워 달라는 요청 하나만 가고, 다른 탭까지 멈추며, 다시 열어도 아무것도 보내지 않는다', async () => {
    const { page, context, sent, kept } = friend, id = (await kept())['growth-visitor']
    const other = await context.newPage(); await other.goto(b.origin + '/'); await other.waitForTimeout(600)
    await page.goto(b.origin + '/'); await page.waitForTimeout(600)
    await page.getByRole('button', { name: '내 기록 설정' }).click()
    assert.match(await dialog(page).textContent(), /지금은 모으고 있어요/)
    await page.waitForTimeout(200)
    const before = b.heard.length, seen = sent.length
    await no(page)
    await until(() => !everything(b.state).includes(id), '지워짐')
    await until(async () => !(await kept())['growth-forget'], '지웠다는 답을 받음')
    await use(page); await other.mouse.move(200, 200, { steps: 9 })
    await page.waitForTimeout(WAIT)
    await page.goto(b.origin + '/signup'); await fill(page); await page.waitForTimeout(600); await other.close()
    assert.deepEqual(b.heard.slice(before).map((h) => JSON.parse(h.body).map((x) => x.type)), [['forget']])
    assert.equal(sent.length - seen, 1)
    assert.deepEqual(await kept(), { 'growth-consent': 'no' })
    assert.ok(!everything(b.state).includes(id))
    assert.equal(await page.evaluate(() => growth.variant('signup-steps')), 'A')
  })

  await check('수집기가 꺼져 있어도 화면은 그대로이고, 그때 그만둔 것은 다음에 열 때 지운다', async () => {
    const v = await visitor()
    await v.page.goto(b.origin + '/'); await yes(v.page)
    const id = (await v.kept())['growth-visitor']
    await until(() => everything(b.state).includes(id), '적힘')
    await b.down()
    await use(v.page); await v.page.goto(b.origin + '/signup'); await fill(v.page)
    assert.equal(await v.page.locator('form + ul li').count(), 1)
    await v.page.evaluate(() => growth.forget())
    await v.page.waitForTimeout(500)
    assert.deepEqual(await v.kept(), { 'growth-consent': 'no', 'growth-forget': id })
    await b.up()
    await v.page.goto(b.origin + '/')
    await until(async () => !(await v.kept())['growth-forget'], '다시 부탁해 지워짐')
    assert.ok(!everything(b.state).includes(id))
  })

  await check('화면의 오류 0건, 수집기 말고 다른 곳으로 나간 요청 0건', () => assert.deepEqual([errors, strays], [[], []]))
  for (const c of contexts) await c.close().catch(() => {})
  if (noisy !== browser) await noisy.close()
  await browser.close(); await b.end()
  return { name, passed, failed }
}

const results = []
for (const name of names.length ? names : ['chromium', 'firefox', 'webkit']) {
  // 먼저 빈 쪽을 하나 열어 본다. 깔려 있지 않거나 이 컴퓨터에서 켜지지 않으면 확인하지 못한 것으로 적는다
  try { const b = await playwright[name].launch(); await (await b.newPage()).goto('about:blank'); await b.close() } catch (e) {
    console.log(`${name}: ${/Executable doesn't exist/.test(String(e)) ? '깔려 있지 않아' : '빈 쪽도 열지 못하고 꺼져서'} 확인하지 못함`)
    continue
  }
  results.push(await run(name))
}
for (const r of results) console.log(`${r.name}: ${r.passed + r.failed}건 가운데 ${r.passed}건 맞음`)
process.exit(results.length && results.every((r) => !r.failed) ? 0 : 1)
