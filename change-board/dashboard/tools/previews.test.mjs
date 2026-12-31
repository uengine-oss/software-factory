// (2026-12-30 drive-preview-without-reauth) 드라이브가 그림을 주지 않는 브라우저 — test.mjs 가 끝에서 부른다.
//   ONLY='미리보기' node dashboard/tools/test.mjs --shots <폴더>
// 드라이브는 진짜 HTTPS 서버(이 파일의 google())다. 구글 쿠키를 실어 보낼지는 시험이 아니라 브라우저가 정한다. 로그인 쿠키가 없으면 실제 드라이브처럼
// 로그인 화면으로 넘어가 끝난다. 서버의 답 차례는 2026-12-30 에 잰 것과 같게 흉내 냈다. 실제 구글 쿠키 · 계정으로는 재지 않는다. 그림과 이름은 지어낸 것.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import https from 'node:https'
import net from 'node:net'
import path from 'node:path'
import { effortExample } from './effort.test.mjs'
import { picture } from './pics.test.mjs'

const SYNC = 'notes/offline-sync', V = '#picView'
const ID = (n) => 'mockpicture0' + n
const listen = (s) => new Promise((ok) => s.listen(0, '127.0.0.1', () => ok(s.address().port)))

// 가짜 구글: drive → lh3 → (로그인이 없으면) 로그인 화면. 앞에 CONNECT 프록시를 두어 브라우저가 진짜 주소로 묻게 한다
async function google(tmp) {
  const key = path.join(tmp, 'g.key'), crt = path.join(tmp, 'g.crt'), seen = []
  if (!fs.existsSync(crt)) execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', crt, '-days', '2', '-subj', '/CN=google.test'], { stdio: 'ignore' })
  const web = https.createServer({ key: fs.readFileSync(key), cert: fs.readFileSync(crt) }, (q, r) => {
    const u = new URL(q.url, 'https://' + q.headers.host), who = (/(?:^|;\s*)SID=(\w+)/.exec(q.headers.cookie || '') || [])[1] || ''
    const go = (to) => { r.writeHead(302, { location: to, 'cache-control': 'no-store' }); r.end() }
    const html = (code, t) => { r.writeHead(code, { 'content-type': 'text/html; charset=utf-8' }); r.end('<title>' + t + '</title>' + t) }
    if (u.host === 'drive.google.com' && u.pathname === '/thumbnail') {
      const id = u.searchParams.get('id'), w = +u.searchParams.get('sz').slice(1)
      seen.push({ id, w, who, site: q.headers['sec-fetch-site'] || '' })
      return who === 'company' ? go(`https://drive.google.com/img?id=${id}&w=${w}`) : who ? html(403, '액세스 권한 필요') : go('https://accounts.google.com/ServiceLogin')
    }
    if (u.pathname === '/img') { r.writeHead(200, { 'content-type': 'image/svg+xml' }); return r.end(picture(u.searchParams.get('id'), +u.searchParams.get('w'))) }
    html(200, u.host === 'accounts.google.com' ? '로그인 — Google 계정' : '드라이브')
  })
  const port = await listen(web), socks = new Set()
  const proxy = (await import('node:http')).createServer((q, r) => { r.writeHead(502); r.end() })
  web.on('tlsClientError', () => {}); web.on('clientError', (e, s) => s.destroy())
  proxy.on('connect', (q, sock) => {
    sock.on('error', () => {})
    if (!/^(drive|accounts)\.google\.com:443$/.test(q.url)) { sock.end('HTTP/1.1 502 Bad Gateway\r\n\r\n'); return }
    const up = net.connect(port, '127.0.0.1', () => { sock.write('HTTP/1.1 200 OK\r\n\r\n'); up.pipe(sock); sock.pipe(up) })
    for (const s of [sock, up]) { socks.add(s); s.on('error', () => { sock.destroy(); up.destroy() }) }
  })
  return { seen, proxy: 'http://127.0.0.1:' + await listen(proxy), close: () => { socks.forEach((s) => s.destroy()); web.close(); proxy.close() } }
}

export async function previewsTests(h) {
  const { check, newPage, signIn, boardReady, shot, hideToast, toSheet, NOW, stand, TMP, playwright, problems } = h
  // 수집기가 담는 것과 같은 JPEG(시험 브라우저로 한 번 그려서)
  let jpeg = null
  const jpegs = async () => {
    if (jpeg) return jpeg
    const b = await playwright.chromium.launch(), p = await b.newPage(), out = {}
    for (const n of [1, 2, 3]) {
      out[ID(n)] = await p.evaluate(async (svg) => { const i = new Image(); i.src = 'data:image/svg+xml,' + encodeURIComponent(svg); await i.decode(); const k = Math.min(1, Math.sqrt(480000 / (i.width * i.height))), c = document.createElement('canvas'); c.width = i.width * k; c.height = i.height * k; c.getContext('2d').drawImage(i, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', .7).split(',')[1] }, picture(ID(n), 2000))
      assert.ok(out[ID(n)].length < 49000, '한 칸 한도')
    }
    await b.close()
    return (jpeg = out)
  }
  // 구현 중 카드의 진행 사진(그림 1) · 그 change 의 화면 시안 셋(1~3)
  const bookOf = async (kept) => {
    const ex = effortExample(NOW), row = ex.effort.effort.rows.find((x) => x[0] === SYNC), col = row.findIndex((v) => String(v).includes(ID(1)))
    row[col] = row[col].replace(/mockpicture01[\s\S]*$/, [1, 2, 3].map((n) => `${ID(n)} 0${n} 화면.png`).join('\n'))
    const c = ex.snapshot.changes.find((x) => x.key === SYNC)
    c.progress = { ...(c.progress || {}), lastAt: new Date(NOW - 60000).toISOString(), stale: false, staleMin: 30, recent: [], media: { count: 3, uploaded: 3, folder: 'https://drive.google.com/drive/folders/EXAMPLEfolder' }, thumb: { id: ID(1), name: '01 목록에서 찾기.png' } }
    const book = toSheet(ex, { contract: '1.44' })
    if (kept) { const j = await jpegs(); book['미리보기'] = [['파일', 'key', '그림'], ['', '', ''], ...kept.map((n) => [ID(n), SYNC, j[ID(n)]])] }
    return book
  }
  const card = `[data-kc-progress-thumb="${ID(1)}"]`
  const look = (page, sel = card + ' img') => page.locator(sel).first().evaluate((n) => ({ ok: n.complete && n.naturalWidth > 0, from: n.src.split(':')[0], broken: n.parentNode.matches('.pt-broken, .pic-broken') }))
  const settled = (page, sel = card) => page.waitForFunction((s) => { const a = document.querySelector(s), i = a && a.querySelector('img'); return i && (a.matches('.pt-broken, .pic-broken') || (i.complete && i.naturalWidth > 0)) }, sel)
  const note = (page) => page.locator(V + ' .pv-note span').textContent()
  const bad = (page, i) => page.waitForFunction((i) => { const x = window.__cb.pics.state(); return x && x.i === i && x.show === 'bad' }, i)
  const reads = (st) => st.pv.length

  // 진짜 쿠키로 — sid: 그 브라우저에 로그인된 구글 계정(company · personal · 없음), block: 제3자 쿠키를 막는 설정
  async function real(tag, { sid, block, kept, ctxOpt = {} }, fn) {
    const g = await google(TMP), dir = path.join(TMP, 'prof-' + tag)
    if (block) { fs.mkdirSync(path.join(dir, 'Default'), { recursive: true }); fs.writeFileSync(path.join(dir, 'Default/Preferences'), JSON.stringify({ profile: { cookie_controls_mode: 1, block_third_party_cookies: true } })) }
    const ctx = await playwright.chromium.launchPersistentContext(dir, { proxy: { server: g.proxy }, ignoreHTTPSErrors: true, serviceWorkers: 'block', viewport: { width: 1280, height: 860 }, locale: 'ko-KR', ...(block ? { channel: 'chromium' } : {}), ...ctxOpt })
    try {
      if (sid) await ctx.addCookies([{ name: 'SID', value: sid, domain: '.google.com', path: '/', secure: true, httpOnly: true, sameSite: 'None' }])
      const st = await stand(ctx, { book: await bookOf(kept) })
      st.pv = []
      ctx.on('request', (q) => { if (/values:batchGet/.test(q.url()) && decodeURIComponent(q.url()).includes("'미리보기'")) st.pv.push(decodeURIComponent(q.url())) })
      const page = await ctx.newPage()
      page.on('pageerror', (e) => problems.push(`[${tag}] pageerror: ${e.message}`))
      await page.clock.install({ time: NOW })
      await signIn(page); await boardReady(page); await hideToast(page)
      await page.locator(card).scrollIntoViewIfNeeded()
      await settled(page)
      await fn({ ctx, page, st, seen: g.seen })
    } finally { await ctx.close(); g.close() }
  }
  const newTab = async (ctx) => { const p = await ctx.newPage(); await p.goto(`https://drive.google.com/thumbnail?id=${ID(1)}&sz=w640`); const u = p.url(); await p.close(); return new URL(u).host + new URL(u).pathname }

  await check('미리보기 — 회사 계정으로 로그인한 크롬: 드라이브 그림이 그대로 보이고 시트의 미리보기는 읽지 않음', () => real('company', { sid: 'company', kept: [1, 2, 3] }, async ({ page, st, seen }) => {
    assert.deepEqual(await look(page), { ok: true, from: 'https', broken: false })
    assert.deepEqual([seen[0].who, seen[0].site], ['company', 'cross-site'])
    assert.equal(reads(st), 0)
  }))

  await check('미리보기 — 다시 일으킴: 다른 사이트의 쿠키를 막은 크롬은 회사 계정으로 로그인했어도 사진이 안 보이고, 새 탭에서는 보임(고치기 전 모습)', () => real('blocked-old', { sid: 'company', block: true }, async ({ ctx, page, seen }) => {
    assert.equal((await look(page)).broken, true)
    assert.equal(seen[0].who, '', '브라우저가 구글 로그인을 싣지 않음')
    assert.equal(await newTab(ctx), 'drive.google.com/img', '같은 브라우저의 새 탭에서는 그림이 열림')
    assert.equal(seen.at(-1).who, 'company')
    await shot(page, 'previews-before-1280.png')
  }))

  await check('미리보기 — 다른 사이트의 쿠키를 막은 크롬: 대시보드 로그인만으로 카드 · 시안이 보이고, 다시 그려도 드라이브에 또 묻지 않음', () => real('blocked', { sid: 'company', block: true, kept: [1, 2, 3] }, async ({ page, st, seen }) => {
    assert.deepEqual(await look(page), { ok: true, from: 'blob', broken: false })
    assert.equal(seen[0].who, '')
    await shot(page, 'previews-card-1280.png')
    const n = seen.length, r = reads(st)
    await page.evaluate(() => window.__cb.ui.render ? window.__cb.ui.render() : window.__cb.ui.board())
    await settled(page)
    assert.deepEqual([(await look(page)).from, seen.length, reads(st)], ['blob', n, r])
    await page.locator(card).click(); await bad(page, 0)
    assert.match(await note(page), /선명한 그림을 불러오지 못해 작은 그림을 늘려 보여 드려요/)
    assert.equal(await page.locator(V + ' .pv-img').count(), 1)
    await shot(page, 'previews-view-1280.png')
  }))

  await check('미리보기 — 개인 계정이 기본인 크롬: 드라이브가 거절해도 미리보기로 보이고, 원본은 대시보드에 들어온 계정으로 엶', () => real('personal', { sid: 'personal', kept: [1] }, async ({ page, seen }) => {
    assert.equal(seen[0].who, 'personal')
    assert.deepEqual(await look(page), { ok: true, from: 'blob', broken: false })
    await page.locator(card).click(); await bad(page, 0)
    assert.match(await page.locator(V + ' [data-pv="source"]').getAttribute('href'), /\/view\?authuser=tester%40example\.com$/)
  }))

  await check('미리보기 — 휴대폰 390 어두움(구글 로그인 없음 · 쿠키 막음): 대시보드 로그인만으로 보임', () => real('phone', { block: true, kept: [1, 2, 3], ctxOpt: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' } }, async ({ page, seen }) => {
    assert.equal(seen[0].who, '')
    assert.deepEqual(await look(page), { ok: true, from: 'blob', broken: false })
    await shot(page, 'previews-card-390.png')
    await page.locator(card).click(); await bad(page, 0)
    await shot(page, 'previews-view-390.png')
  }))

  // ---------- 가짜 답으로(빠른 시험) ----------
  const fake = async (tag, { kept, scope, media, init, ctxOpt, over } = {}) => {
    const p = await newPage('previews-' + tag, ctxOpt, { book: await bookOf(kept) }, init)
    p.net = { drive: [], media: [], ok: false }; p.st.pv = []
    await p.ctx.route(/^https:\/\/drive\.google\.com\/thumbnail\?/, (r) => { const u = new URL(r.request().url()), id = u.searchParams.get('id'); p.net.drive.push(id); return p.net.ok ? r.fulfill({ contentType: 'image/svg+xml', body: picture(id, 640) }) : r.fulfill({ contentType: 'text/html', body: '로그인' }) })
    await p.ctx.route(/^https:\/\/www\.googleapis\.com\/drive\/v3\/files\/[^?]+\?alt=media/, (r) => { const id = /files\/([^?]+)/.exec(r.request().url())[1]; p.net.media.push([id, r.request().headers().authorization]); return media ? media(r, id) : r.fulfill({ status: 404, json: {} }) })
    p.ctx.on('request', (q) => { if (/values:batchGet/.test(q.url()) && decodeURIComponent(q.url()).includes("'미리보기'")) p.st.pv.push(decodeURIComponent(q.url())) })
    if (over) await p.ctx.route((u) => /values:batchGet/.test(u.pathname) && u.search.includes(encodeURIComponent('미리보기')), (r) => r.fulfill({ status: 401, headers: { 'access-control-allow-origin': '*' }, json: {} }))
    if (scope) await p.page.addInitScript((s) => { window.__gisIncludeGranted = true; window.__gisGranted = [s] }, scope)
    await signIn(p.page); await boardReady(p.page); await hideToast(p.page)
    await p.page.locator(card).scrollIntoViewIfNeeded(); await settled(p.page)
    return p
  }
  const drawer = async (page) => { await page.evaluate((k) => window.__cb.open(k), SYNC); const r = page.locator('#drawer .q-card .pic-c'); await r.first().waitFor(); await page.waitForFunction(() => [...document.querySelectorAll('#drawer .q-card .pic-c')].every((a) => a.matches('.pic-broken') || (a.querySelector('img').complete && a.querySelector('img').naturalWidth))); return r }

  await check('미리보기 — 함께 나온 그림은 한 번에 모아 읽고, 1분 읽기에는 딸려 오지 않음 · 까닭은 처음 한 번만 길게', async () => {
    const { ctx, page, st, net } = await fake('batch', { kept: [1, 2, 3] })
    assert.equal(st.pv.length, 2, '자리 한 번 · 그 줄 한 번')
    assert.ok(!st.pv.some((u) => /'변경'/.test(u)), '보드 읽기와 따로')
    const pics = await drawer(page)
    assert.deepEqual(await pics.evaluateAll((n) => n.map((a) => a.querySelector('img').src.split(':')[0])), ['blob', 'blob', 'blob'])
    assert.equal(st.pv.length, 3, '자리는 1분 동안 다시 읽지 않고, 남은 두 장은 한 번에')
    assert.equal((st.pv[2].match(/ranges=/g) || []).length, 2)
    await pics.nth(0).click(); await bad(page, 0)
    assert.match(await note(page), /선명한 그림을 불러오지 못해 작은 그림을 늘려 보여 드려요/)
    await page.keyboard.press('ArrowRight'); await bad(page, 1)
    assert.equal(await note(page), '작은 그림을 늘려 보여 드려요.')
    net.ok = true // 드라이브가 다시 주면 「다시 불러오기」로 큰 그림
    await page.locator(V + ' [data-pv="again"]').click()
    await page.waitForFunction(() => window.__cb.pics.state().show === 'full')
    assert.equal(net.media.length, 0, '드라이브 권한이 없는 사람의 토큰은 드라이브로 보내지 않음')
    await ctx.close()
  })

  await check('미리보기 — 이미 허락한 드라이브 읽기 권한이 있으면 미리보기가 없어도 원본이 보이고, 볼 권한이 없으면 그렇게 말함', async () => {
    const READ = 'https://www.googleapis.com/auth/drive.readonly'
    const { ctx, page, net } = await fake('token', { scope: READ, media: (r, id) => (id === ID(2) ? r.fulfill({ status: 403, json: {} }) : r.fulfill({ contentType: 'image/svg+xml', headers: { 'access-control-allow-origin': '*' }, body: picture(id, 1280) })) })
    assert.deepEqual(await look(page), { ok: true, from: 'blob', broken: false })
    const pics = await drawer(page)
    assert.deepEqual(await pics.evaluateAll((n) => n.map((a) => a.matches('.pic-broken'))), [false, true, false])
    await pics.nth(0).click(); await page.waitForFunction(() => window.__cb.pics.state().show === 'full')
    await page.keyboard.press('ArrowRight'); await bad(page, 1)
    assert.match(await note(page), /볼 권한이 없거나 파일이 지워졌어요/)
    assert.ok(net.media.every(([, a]) => /^Bearer tok-/.test(a)))
    const asked = await page.evaluate(() => (window.__gisReqs || []).map((x) => x.scope || ''))
    assert.ok(!asked.some((s) => /drive/.test(s)), '새 권한을 묻지 않음')
    await ctx.close()
  })

  await check('미리보기 — 로그인이 끝났으면 그렇게 말하고 그림 때문에 로그인 창을 띄우지 않음 · 미리보기도 권한도 없으면 원본 열기로', async () => {
    const { ctx, page } = await fake('none', {})
    assert.equal((await look(page)).broken, true)
    await page.locator(card).click(); await bad(page, 0)
    assert.match(await note(page), /회사 구글 계정으로 원본을 열어 보세요/)
    assert.ok(await page.locator(V + ' [data-pv="source"]').isVisible())
    await page.clock.setSystemTime(NOW + 3590 * 1000)
    await page.locator(V + ' [data-pv="again"]').click(); await page.waitForTimeout(300); await bad(page, 0)
    assert.match(await note(page), /다시 로그인해 주세요/)
    assert.ok(!(await page.locator('.cb-gate').isVisible()))
    await ctx.close()
  })

  await check('미리보기 — 구글이 토큰을 먼저 거절해도 그림 때문에 로그인 창을 띄우지 않음 · 미리보기가 없는 그림은 다시 그릴 때마다 또 묻지 않음', async () => {
    const a = await fake('over', { kept: [1], over: true })
    await a.page.locator(card).click(); await bad(a.page, 0)
    assert.match(await note(a.page), /다시 로그인해 주세요/)
    assert.ok(!(await a.page.locator('.cb-gate').isVisible()))
    await a.ctx.close()
    for (let i = problems.length - 1; i >= 0; i--) if (/^\[previews-over\] console: .*status of 401/.test(problems[i])) problems.splice(i, 1) // 이 시험이 일부러 만든 401
    const b = await fake('missing', { kept: [2] })
    assert.equal(b.st.pv.length, 1, '자리만 읽음')
    await b.page.clock.setSystemTime(NOW + 90 * 1000)
    await b.page.evaluate(() => window.__cb.ui.render ? window.__cb.ui.render() : window.__cb.ui.board())
    await settled(b.page)
    assert.deepEqual([(await look(b.page)).broken, b.st.pv.length], [true, 1])
    await b.ctx.close()
  })

  await check('미리보기 — 읽는 사이 줄이 바뀌면 다른 그림을 보이지 않고 자리부터 다시 읽음', async () => {
    const { ctx, page, st } = await fake('moved', { kept: [1, 2, 3] })
    const t = st.book['미리보기']; [t[3], t[4]] = [t[4], t[3]]
    const pics = await drawer(page)
    const j = await jpegs()
    const same = await pics.evaluateAll(async (n) => Promise.all(n.map(async (a) => { const u = new Uint8Array(await (await fetch(a.querySelector('img').src)).arrayBuffer()); return btoa(u.reduce((s, x) => s + String.fromCharCode(x), '')) })))
    assert.deepEqual(same.map((x, i) => x === j[ID(i + 1)]), [true, true, true])
    await ctx.close()
  })
}
