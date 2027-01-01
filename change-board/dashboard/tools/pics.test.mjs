// (2026-12-29 image-carousel) 그림 크게 보기 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 예상 시간 시험의 예시 시트 · 그림은 지어낸 것).
//   ONLY='그림 보기' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 누른 즉시 작은 그림 → 큰 그림으로 바꿈 · 묶음 전체를 미리 받고 한 번 받은 것은 다시 받지 않음 · 단추 · ← → · Home · End · 작은 그림 줄 · 끝에서 처음으로 · 밀기 ·
// Esc · 뒤로 가기 · 닫기는 보기만 닫음 · 초점 · 1분 읽기 · 못 받음과 다시 받기 · 진행 사진 · 첨부 · 글 속 그림 · 붙여 넣은 그림 · 그림 아닌 첨부는 그대로 · 폭 390 · 820 · 1280.
import assert from 'node:assert/strict'
import { effortExample } from './effort.test.mjs'

const SYNC = 'notes/offline-sync', ASK = 'A-1205-11'
const SHOTS5 = [['mockpicture01', '01 목록에서 찾기.png', 1280, 800], ['mockpicture02', '02 겹친 글 견주기.png', 1280, 800], ['mockpicture03', '03 알림 390.png', 780, 1688], ['mockpicture04', '04 고르기 390.png', 780, 1688], ['mockpicture05', '05 끝난 뒤 390.png', 780, 1688]]
const HUE = ['#2a78d6', '#7b3fe4', '#0f8a6a', '#b8551b', '#a22b61']
// 지어낸 화면 그림. 큰 그림에는 「선명」, 작은 그림에는 「작은 그림」이라고 적혀 있다
export function picture(id, w) {
  const i = Math.max(0, SHOTS5.findIndex((x) => x[0] === id)), [, name, W, H] = SHOTS5[i], k = Math.min(1, w / W), tall = H > W, c = HUE[i], m = tall ? 56 : 48
  const rows = Array.from({ length: tall ? 8 : 4 }, (_, r) => `<rect x="${m}" y="${220 + r * 150}" width="${W - m * 2}" height="118" rx="16" fill="#fff" stroke="#dfe3ea"/><circle cx="${m + 54}" cy="${279 + r * 150}" r="24" fill="${c}" opacity="${.25 + r * .08}"/><rect x="${m + 100}" y="${254 + r * 150}" width="${(W - 330) * (.5 + (r * 37 % 50) / 100)}" height="18" rx="9" fill="#4b5563"/><rect x="${m + 100}" y="${288 + r * 150}" width="${(W - 330) * .42}" height="14" rx="7" fill="#c3c9d3"/>`).join('')
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W * k}" height="${H * k}" viewBox="0 0 ${W} ${H}"><rect width="${W}" height="${H}" fill="#f4f5f7"/><rect width="${W}" height="150" fill="${c}"/><text x="${m}" y="94" font-family="sans-serif" font-weight="700" font-size="44" fill="#fff">${name.replace(/\.png$/, '')}</text>${rows}</svg>`
}

export async function picsTests(h) {
  const { check, newPage, signIn, boardReady, shot, hideToast, toSheet, NOW } = h
  const start = async (tag, ctxOpt, opt = {}) => {
    const p = await newPage('pics-' + tag, ctxOpt)
    const net = { small: {}, big: {}, hold: null, fail: new Set(), held: [] }
    await p.ctx.route(/^https:\/\/drive\.google\.com\/(thumbnail\?|file\/|drive\/)/, async (r) => {
      const u = new URL(r.request().url()), id = u.searchParams.get('id'), w = +(u.searchParams.get('sz') || 'w0').slice(1)
      if (!id) return r.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>드라이브</title>' })
      const kind = w >= 2000 ? 'big' : 'small'
      net[kind][id] = (net[kind][id] || 0) + 1
      if (net.fail.has(kind + ':' + id) || net.fail.has(kind)) return r.fulfill({ status: 403, body: '' })
      if (net.hold && net.hold(kind, id)) await new Promise((ok) => net.held.push(ok))
      r.fulfill({ status: 200, contentType: 'image/svg+xml', headers: { 'cache-control': 'no-store' }, body: picture(id, w) }).catch(() => {})
    })
    const ex = effortExample(NOW)
    const row = ex.effort.effort.rows.find((x) => x[0] === SYNC)
    const col = row.findIndex((v) => String(v).includes('mockpicture01'))
    assert.ok(col > 0, '시안 칸')
    row[col] = row[col].replace(/mockpicture01[\s\S]*$/, SHOTS5.map(([id, name]) => id + ' ' + name).join('\n'))
    if (opt.edit) opt.edit(ex)
    p.st.book = toSheet(ex, { contract: '1.44' })
    if (opt.book) opt.book(p.st.book)
    await signIn(p.page); await boardReady(p.page); await hideToast(p.page)
    return { ...p, net, release: () => { net.hold = null; net.held.splice(0).forEach((f) => f()) } }
  }
  const V = '#picView'
  const state = (page) => page.evaluate(() => window.__cb.pics.state())
  const at = async (page, i, show = 'full') => page.waitForFunction(([i, s]) => { const x = window.__cb.pics.state(); return x && x.i === i && (!s || x.show === s) }, [i, show])
  const openAsk = async (page) => { await page.evaluate((k) => window.__cb.open(k), SYNC); const r = page.locator(`#drawer .q-card[data-ask="${ASK}"] .pic-c`); await r.first().waitFor(); return r }
  const closed = (page) => page.waitForFunction(() => !document.querySelector('#picView').open)
  const drawerOpen = (page) => page.locator('#drawer').isVisible()

  await check('그림 보기 — 누른 즉시 작은 그림이 크게, 선명한 그림이 오면 같은 자리에서 바뀜 · 다음은 기다림 없이 · 끝에서 처음으로 · 한 장을 한 번만 받음', async () => {
    const { ctx, page, net, release } = await start('fast', {})
    net.hold = (kind) => kind === 'big'
    const pics = await openAsk(page)
    assert.equal(await pics.count(), 5)
    await page.waitForFunction(() => [...document.querySelectorAll('#drawer .q-card .pic-c img')].filter((n) => n.complete && n.naturalWidth).length >= 3)
    const before = page.context().pages().length
    await pics.nth(1).click()
    await at(page, 1, 'small')
    assert.equal(await page.locator(V + ' .pv-count').textContent(), '2 / 5')
    assert.equal(await page.locator(V + ' .pv-name').textContent(), '02 겹친 글 견주기.png')
    const box = () => page.locator(V + ' .pv-img').boundingBox()
    const small = await box()
    assert.equal(await page.locator(V + ' .pv-img').evaluate((n) => n.naturalWidth), 800)
    release()
    await at(page, 1)
    assert.deepEqual(await box(), small, '선명한 그림으로 바뀔 때 자리와 크기가 그대로')
    assert.equal(await page.locator(V + ' .pv-img').evaluate((n) => n.naturalWidth), 1280)
    await page.waitForFunction(() => document.querySelectorAll('#picView .pv-t img').length === 5)
    // 그 뒤로는 모두 와 있다 — 누른 그 순간 선명하다
    const seen = await page.evaluate(() => { const out = []; for (let k = 0; k < 6; k++) { document.querySelector('#picView .pv-next').click(); const s = window.__cb.pics.state(); out.push([s.i, s.show, document.querySelector('#picView .pv-img').complete]) } return out })
    assert.deepEqual(seen, [[2, 'full', true], [3, 'full', true], [4, 'full', true], [0, 'full', true], [1, 'full', true], [2, 'full', true]])
    assert.deepEqual(SHOTS5.map((x) => net.big[x[0]]), [1, 1, 1, 1, 1], '큰 그림은 한 장에 한 번')
    assert.ok(Object.values(net.big).every((n) => n === 1), '맨 위의 진행 사진도 한 번: ' + JSON.stringify(net.big))
    assert.ok(Object.values(net.small).every((n) => n === 1), '작은 그림도 한 번: ' + JSON.stringify(net.small))
    assert.equal(page.context().pages().length, before, '새 탭을 열지 않음')
    await shot(page, 'pics-1280.png')
    await page.locator(V + ' [data-pv="close"]').click(); await closed(page)
    await pics.nth(0).click(); await at(page, 0)
    assert.deepEqual(SHOTS5.map((x) => net.big[x[0]]), [1, 1, 1, 1, 1], '다시 열어도 다시 받지 않음')
    // (aicto-sees-open-picture) 「그림 닫고 저 시안 띄워 줘」 — 닫자마자 다른 그림을 열어도 늦게 온 닫힘 알림이 새 그림을 지우지 않는다
    await page.evaluate(() => { const P = window.__cb.pics; P.close(); P.openList([{ id: 'mockpicture03', name: '03' }, { id: 'mockpicture04', name: '04' }], 1) })
    await page.waitForTimeout(300)
    await at(page, 1, '')
    assert.equal(await page.locator(V + ' .pv-t').count(), 2)
    await ctx.close()
  })

  await check('그림 보기 — 큰 그림은 줄이 보일 때 미리 받아 첫 누름부터 선명 · 데이터 절약이면 미리 받지 않음', async () => {
    const a = await start('warm', {})
    const pics = await openAsk(a.page)
    await a.page.waitForFunction(() => [...document.querySelectorAll('#drawer .q-card .pic-c img')].every((n) => n.complete && n.naturalWidth))
    await a.page.waitForTimeout(400)
    assert.deepEqual(SHOTS5.map((x) => x[0]).filter((id) => !a.net.big[id]), [], '누르기 전에 다 받음')
    assert.ok(Object.keys(a.net.big).length <= 6, '물음의 다섯 장과 맨 위의 진행 사진 한 장까지만: ' + Object.keys(a.net.big))
    await pics.nth(3).evaluate((n) => n.click())
    assert.equal((await state(a.page)).show, 'full')
    await a.ctx.close()
    const b = await start('save', {})
    await b.page.evaluate(() => Object.defineProperty(navigator, 'connection', { configurable: true, value: { saveData: true } }))
    await openAsk(b.page)
    await b.page.waitForTimeout(500)
    assert.equal(Object.keys(b.net.big).length, 0)
    await b.ctx.close()
  })

  await check('그림 보기 — 글쇠 ← → Home End · 작은 그림 줄 · 초점은 안에서만 · Esc 는 보기만 닫고 보던 자리로 · 원본 열기', async () => {
    const { ctx, page } = await start('keys', {})
    const pics = await openAsk(page)
    await page.locator('#drawerBody').evaluate((n) => { n.scrollTop = 60 })
    await pics.nth(0).focus() // (물음이 결과물 아래로 와서, 초점을 주면 그 자리까지 굴러간다)
    const top = await page.locator('#drawerBody').evaluate((n) => n.scrollTop)
    await page.keyboard.press('Enter'); await at(page, 0)
    assert.equal(await page.evaluate(() => document.activeElement.dataset.pv), 'next')
    assert.equal(await page.locator(V).getAttribute('aria-label'), '그림 크게 보기')
    await page.keyboard.press('Enter'); await at(page, 1)
    await page.keyboard.press('ArrowRight'); await at(page, 2)
    await page.keyboard.press('ArrowLeft'); await at(page, 1)
    await page.keyboard.press('End'); await at(page, 4)
    assert.match(await page.locator(V + ' .pv-live').textContent(), /5번째.*05 끝난 뒤 390/)
    await page.keyboard.press('ArrowRight'); await at(page, 0)
    await page.keyboard.press('ArrowLeft'); await at(page, 4)
    await page.locator(V + ' .pv-t').nth(2).click(); await at(page, 2)
    assert.equal(await page.locator(V + ' .pv-t[aria-current="true"]').count(), 1)
    assert.equal(await page.locator(V + ' [data-pv="source"]').getAttribute('href'), 'https://drive.google.com/file/d/mockpicture03/view?authuser=tester%40example.com', '대시보드에 들어온 계정으로 연다')
    for (let k = 0; k < 14; k++) { await page.keyboard.press('Tab'); assert.ok(await page.evaluate(() => !!document.activeElement.closest('#picView')), 'Tab ' + k) }
    for (let k = 0; k < 12; k++) { await page.keyboard.press('Shift+Tab'); assert.ok(await page.evaluate(() => !!document.activeElement.closest('#picView')), 'Shift+Tab ' + k) }
    await page.locator(V + ' .pv-pic').click({ position: { x: 5, y: 5 } }) // 빈 곳을 눌러 초점이 풀려도
    await page.keyboard.press('ArrowRight'); await at(page, 3)
    await page.keyboard.press('Escape'); await closed(page)
    assert.ok(await drawerOpen(page), '자세히는 그대로')
    assert.equal(await page.locator('#drawerBody').evaluate((n) => n.scrollTop), top)
    assert.equal(await page.evaluate(() => document.activeElement.dataset.pic), 'mockpicture01', '누른 그림으로 초점이 돌아옴')
    const left = await pics.nth(0).evaluate((n) => { let p = null; const f = (e) => { p = e.defaultPrevented; e.preventDefault() }; window.addEventListener('click', f, { once: true }); n.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, metaKey: true })); return p })
    assert.equal(left, false, 'Cmd · Ctrl 을 누르고 누르면 브라우저가 새 탭으로 열게 둠')
    assert.equal(await state(page), null)
    await ctx.close()
  })

  await check('그림 보기 — 뒤로 가기는 보기만, 한 번 더 누르면 자세히를 닫음 · 단추로 닫은 뒤의 뒤로 가기는 자세히', async () => {
    const { ctx, page } = await start('back', {})
    const pics = await openAsk(page)
    await pics.nth(0).click(); await at(page, 0)
    await page.goBack(); await closed(page)
    assert.ok(await drawerOpen(page))
    await pics.nth(1).click(); await at(page, 1)
    await page.locator(V + ' [data-pv="close"]').click(); await closed(page); await page.waitForTimeout(150)
    assert.ok(await drawerOpen(page))
    await page.goBack(); await page.waitForTimeout(150)
    assert.ok(!(await drawerOpen(page)))
    await ctx.close()
  })

  await check('그림 보기 — 보는 동안 뒤 화면이 다시 그려져도 그대로, 쓰던 답과 고른 안도 남고 닫으면 같은 그림으로', async () => {
    const { ctx, page } = await start('redraw', {})
    const pics = await openAsk(page)
    const radio = page.locator(`#drawer .q-card[data-ask="${ASK}"] input[type=radio]`).nth(1)
    if (await radio.count()) await radio.check()
    await pics.nth(2).click(); await at(page, 2); await page.keyboard.press('ArrowRight'); await at(page, 3)
    await page.evaluate(() => window.__cb.ui.drawer())
    assert.equal((await state(page)).i, 3)
    await page.keyboard.press('Escape'); await closed(page)
    assert.equal(await page.evaluate(() => [document.activeElement.dataset.pic, !!document.activeElement.closest('.q-card')].join()), 'mockpicture03,true')
    if (await radio.count()) assert.ok(await radio.isChecked())
    await ctx.close()
  })

  await check('그림 보기 — 못 받으면 까닭 · 다시 불러오기 · 원본 열기, 넘기기는 계속 됨', async () => {
    const { ctx, page, net } = await start('bad', {})
    net.fail.add('big:mockpicture02')
    const pics = await openAsk(page)
    await page.waitForFunction(() => document.querySelectorAll('#drawer .q-card .pic-c img')[1].naturalWidth)
    await pics.nth(1).click(); await at(page, 1, 'bad')
    assert.match(await page.locator(V + ' .pv-note').textContent(), /작은 그림/)
    assert.equal(await page.locator(V + ' .pv-img').count(), 1, '작은 그림은 남음')
    await shot(page, 'pics-bad-small-1280.png')
    await page.keyboard.press('ArrowRight'); await at(page, 2)
    assert.equal(await page.locator(V + ' .pv-note').textContent(), '')
    await page.keyboard.press('ArrowLeft'); await at(page, 1, 'bad')
    net.fail.clear()
    await page.locator(V + ' [data-pv="again"]').click(); await at(page, 1)
    await page.keyboard.press('Escape'); await closed(page)
    // 아주 작은 원본은 두 배까지만 키운다 · 연결이 끊겼으면 그렇게 말한다
    const tiny = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30"><rect width="40" height="30" fill="#2a78d6"/></svg>')
    await page.evaluate((u) => { const n = document.querySelector('#drawer .q-card .pic-c'); n.removeAttribute('data-pic'); n.setAttribute('data-pic-url', u); n.click() }, tiny)
    await at(page, 0)
    assert.deepEqual(await page.locator(V + ' .pv-img').evaluate((n) => [n.style.maxWidth, n.style.maxHeight]), ['80px', '60px'])
    await page.keyboard.press('Escape'); await closed(page)
    await ctx.setOffline(true)
    await page.evaluate(() => { const n = document.querySelector('#drawer .q-card .pic-c'); n.setAttribute('data-pic-url', 'https://example.com/none.png'); n.click() })
    await at(page, 0, 'bad')
    assert.match(await page.locator(V + ' .pv-note').textContent(), /인터넷 연결이 끊겨/)
    await ctx.close()
    const b = await start('bad-all', {})
    b.net.fail.add('big'); b.net.fail.add('small')
    const all = await openAsk(b.page)
    await b.page.waitForFunction(() => document.querySelectorAll('#drawer .q-card .pic-broken').length)
    await all.nth(0).click(); await at(b.page, 0, 'bad')
    assert.match(await b.page.locator(V + ' .pv-note').textContent(), /회사 구글 계정/)
    assert.ok(await b.page.locator(V + ' [data-pv="source"]').isVisible())
    await shot(b.page, 'pics-bad-1280.png')
    await b.ctx.close()
  })

  await check('그림 보기 — 진행 사진 · 요청의 그림 · 글 속 그림이 같은 보기, 그림이 아닌 첨부는 예전처럼', async () => {
    const F = 'https://drive.google.com/file/d/'
    const { ctx, page } = await start('all', {}, { edit: (ex) => {
      const who = ex.events[0][1], when = ex.events[0][0]
      ex.events.push([when, who, 'auto', 'propose', 'review=none\n\n목록이 좁아요.\n\n첨부:\n- kind=file mime=image/png 붙여 넣은 그림 20-41-07.png ' + F + 'mockpicture01/view\n- kind=file mime=image/jpeg 넓은 화면 ' + F + 'mockpicture02/view\n- kind=file mime=application/pdf 회의록.pdf ' + F + 'EXAMPLEpdf00000/view', '', '접수 — 저장소 배분 대기'])
    } })
    const id = await page.evaluate(() => [...document.querySelectorAll('.rq-card')].map((n) => n.dataset.rqId).pop())
    const req = await page.evaluate(() => window.__cb.state.events.filter((e) => e.kind === 'propose' && /회의록/.test(e.text)).map((e) => 'row:' + e.row)[0]) || id
    await page.evaluate((k) => window.__cb.open(k), req)
    const d = page.locator('#drawer .rq-detail')
    await d.waitFor()
    assert.equal(await d.locator('.pic-c').count(), 2)
    assert.deepEqual(await d.locator('.rq-att a').allTextContents(), ['회의록.pdf'])
    assert.equal(await d.locator('.rq-att a[data-pic]').count(), 0)
    await d.locator('.pic-c').nth(1).click(); await at(page, 1)
    assert.equal(await page.locator(V + ' .pv-count').textContent(), '2 / 2')
    await page.keyboard.press('Escape'); await closed(page)
    // 글 속 그림 · 그림 이름의 링크 · 링크 안의 그림
    await page.evaluate((F) => {
      const b = document.createElement('div'); b.className = 'md'; b.id = 'mdTry'; b.style.cssText = 'position:fixed;left:0;top:0;z-index:99;background:#fff'
      b.innerHTML = window.__cb.md('![첫 화면](' + F + 'mockpicture01/view)\n\n[고친 뒤.png](' + F + 'mockpicture04/view) · [표.pdf](' + F + 'EXAMPLEpdf00000/view)\n\n[![그림](https://drive.google.com/thumbnail?id=mockpicture05)](https://example.com/a)')
      document.body.appendChild(b)
    }, F)
    assert.deepEqual(await page.locator('#mdTry a').evaluateAll((n) => n.map((a) => [a.dataset.pic || '', a.textContent, a.querySelectorAll('a').length])), [['mockpicture01', '', 0], ['mockpicture04', '고친 뒤.png', 0], ['', '표.pdf', 0], ['', '', 0]])
    await page.locator('#mdTry a').first().click(); await at(page, 0)
    await page.keyboard.press('ArrowRight'); await at(page, 1)
    assert.equal(await page.locator(V + ' .pv-name').textContent(), '고친 뒤.png')
    await page.keyboard.press('Escape'); await closed(page)
    await ctx.close()
  })

  await check('그림 보기 — 새 요청에 붙인 그림도 보내기 전에 크게, 빼면 줄에서 사라짐', async () => {
    const { ctx, page } = await start('new', {})
    await page.locator('#newReqBtn').click()
    const svg = (id) => Buffer.from(picture(id, 2000))
    await page.setInputFiles('#nrFile', [{ name: '화면 하나.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(picture('mockpicture01', 2000).replace('<rect', '<script>top.__ran = 1; window.__ran = 1</script><rect')) }, { name: '메모.txt', mimeType: 'text/plain', buffer: Buffer.from('메모') }, { name: '화면 둘.svg', mimeType: 'image/svg+xml', buffer: svg('mockpicture03') }])
    assert.equal(await page.locator('#nrFiles .nr-pic').count(), 2)
    assert.equal(await page.locator('a[href^="blob:"]').count(), 0)
    await page.locator('#nrFiles .nr-pic').nth(1).click(); await at(page, 1)
    assert.equal(await page.locator(V + ' [data-pv="source"]').isVisible(), false, '이 기기의 파일은 새 탭으로 여는 길이 없음')
    await page.keyboard.press('Escape'); await closed(page)
    assert.ok(await page.locator('#newDrawer').isVisible(), '새 요청은 그대로')
    await shot(page, 'pics-new-request-1280.png')
    await page.locator('#nrFiles .nr-pic').nth(0).click({ modifiers: ['ControlOrMeta'] })
    assert.equal(ctx.pages().length, 1)
    assert.equal(await page.evaluate(() => window.__ran), undefined, 'SVG 안의 스크립트가 돌지 않음')
    if (await state(page)) { await page.keyboard.press('Escape'); await closed(page) }
    await page.locator('#nrFiles .nr-x').nth(2).click()
    assert.equal(await page.locator('#nrFiles .nr-pic').count(), 1)
    await ctx.close()
  })

  for (const [w, hgt, tag] of [[390, 844, 'mobile'], [820, 1180, 'tablet'], [1280, 800, 'pc'], [844, 390, 'side']]) {
    await check('그림 보기 — 폭 ' + w + ' 에서 잘리지 않음' + (w === 390 ? ' · 밀어서 넘기기 · 짧게 밀면 제자리' : ''), async () => {
      const { ctx, page } = await start(tag, { viewport: { width: w, height: hgt }, hasTouch: w < 900, isMobile: w < 900, colorScheme: w === 820 || w === 844 ? 'dark' : 'light' })
      const pics = await openAsk(page)
      for (const i of [1, 2]) {
        await pics.nth(i).evaluate((n) => n.click()); await at(page, i)
        const bad = await page.evaluate(() => {
          const out = [], W = innerWidth, H = innerHeight, im = document.querySelector('#picView .pv-img'), r = im.getBoundingClientRect(), s = document.querySelector('#picView .pv-stage').getBoundingClientRect()
          if (r.left < s.left || r.right > s.right || r.top < s.top - 0.5 || r.bottom > s.bottom + 0.5) out.push('그림이 자리를 넘음')
          for (const n of document.querySelectorAll('#picView .pv-btn, #picView .pv-nav, #picView .pv-strip')) { const b = n.getBoundingClientRect(); if (b.width && (b.left < -0.5 || b.right > W + 0.5 || b.top < -0.5 || b.bottom > H + 0.5)) out.push(n.className) }
          for (const n of document.querySelectorAll('#picView .pv-btn:not([hidden])')) { const b = n.getBoundingClientRect(); if (b.width && (b.height < 44 || n.scrollWidth > n.clientWidth + 1)) out.push('작거나 잘린 단추 ' + n.textContent) }
          return out
        })
        assert.deepEqual(bad, [])
        await shot(page, `pics-${w}-${i + 1}.png`)
        await page.evaluate(() => document.querySelector('#picView [data-pv="close"]').click()); await closed(page); await page.waitForTimeout(80)
      }
      if (w === 390) {
        await pics.nth(0).evaluate((n) => n.click()); await at(page, 0)
        const cdp = await ctx.newCDPSession(page)
        const drag = async (from, to, y = 400) => {
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: from, y }] })
          for (let k = 1; k <= 6; k++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: from + (to - from) * k / 6, y }] })
          await page.waitForTimeout(120) // 천천히
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
        }
        await drag(300, 120); await at(page, 1)
        await drag(370, 200); await at(page, 2) // 단추 위에서 시작해도 한 장만
        await drag(100, 280); await at(page, 1)
        await drag(200, 185); await page.waitForTimeout(100)
        assert.equal((await state(page)).i, 1, '조금 밀면 그대로')
        await page.evaluate(() => Object.defineProperty(window.visualViewport, 'scale', { configurable: true, value: 2 }))
        await drag(300, 90)
        assert.equal((await state(page)).i, 1, '키운 동안에는 넘기지 않음')
        await page.evaluate(() => { delete window.visualViewport.scale })
        assert.equal(await page.locator(V + ' .pv-pic').evaluate((n) => n.style.transform), '')
        await page.goBack(); await closed(page)
        assert.ok(await drawerOpen(page))
      }
      await ctx.close()
    })
  }
}
