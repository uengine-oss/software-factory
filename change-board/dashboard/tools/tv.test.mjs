// (2026-12-30 journal-tv-mode) 저널 TV 모드 — test.mjs 가 끝에서 부른다(가짜 Google · 지어낸 소식과 그림 · 흉내 낸 유튜브 재생기).
//   ONLY='TV 모드' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 켜기 · 차례 · 저절로 넘어감 · 한 바퀴와 새 소식 · 멈춤 · 자세히와 돌아오기 · 리모컨 · 영상 · 그림을 못 받음 · 비공개 · 못 읽음 · 로그인 · 권한 · 새 판 ·
// 사흘을 켜 둔 것만큼 시간을 돌려도 화면 조각 · 메모리가 늘지 않음 · 1920 · 1280 · 390.
// 묻기는 AI CTO 화면에서만 되므로 voice/tests/e2e/tv_flow.py 가 본다.
import assert from 'node:assert/strict'
import { talkExample, TALK_HEAD } from './talk.test.mjs'
import { tvExample, without, screen, LATER, TV } from './tv-example.mjs'

const { LINK, TODO, LOGIN, PHOTO, CAL, PRINT, SYNC, TRASH } = TV
const PLAYER = (id) => `<!doctype html><title>재생기 흉내</title><style>html,body{margin:0;height:100%;overflow:hidden}svg{width:100%;height:100%}</style>${screen(id).replace('<svg ', '<svg preserveAspectRatio="xMidYMid slice" ')}<script>addEventListener('message',(e)=>{let d;try{d=JSON.parse(e.data)}catch(x){return}(window.got=window.got||[]).push(d.func||d.event);if(d.event==='listening')parent.postMessage(JSON.stringify({event:'infoDelivery',info:{playerState:1}}),'*')})</script>`

export async function tvTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, problems, NOW } = h
  let made = null
  const example = () => { made = made || JSON.stringify(tvExample(NOW)); return JSON.parse(made) }
  const iso = (t) => new Date(t + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const start = async (tag, opt = {}, edit, init, sheet = {}) => {
    const p = await newPage('tv-' + tag, { viewport: { width: 1280, height: 720 }, ...opt }, {}, init)
    const net = { fail: new Set(), asked: [], noVideo: false }, page = p.page
    await p.ctx.route(/^https:\/\/drive\.google\.com\//, (r) => { const id = new URL(r.request().url()).searchParams.get('id'); net.asked.push(id); return net.fail.has(id) ? r.fulfill({ status: 403, body: '' }) : r.fulfill({ status: 200, contentType: 'image/svg+xml', body: screen(id) }) })
    await p.ctx.route(/^https:\/\/i\.ytimg\.com\//, (r) => { const id = r.request().url().split('/vi/')[1].split('/')[0]; net.asked.push(id); return r.fulfill({ contentType: 'image/svg+xml', body: screen(id) }) })
    await p.ctx.route(/^https:\/\/www\.youtube-nocookie\.com\//, (r) => { const id = new URL(r.request().url()).pathname.split('/').pop(); net.asked.push(id); return net.noVideo ? r.fulfill({ contentType: 'text/html', body: '<title>x</title><p>재생할 수 없는 영상</p>' }) : r.fulfill({ contentType: 'text/html; charset=utf-8', body: PLAYER(id) }) })
    const ex = without(example(), LATER)
    if (edit) edit(ex)
    const put = (s = sheet) => { p.st.book = toSheet(ex, { contract: '1.45', ...s }); if (ex.talk) { p.st.book['저널 의견'] = [TALK_HEAD, ...ex.talk]; p.st.book['저널 의견 쓰기'] = [['계정'], ['']] } }
    put()
    await signIn(page); await boardReady(page); await hideToast(page)
    const update = async (fn, s) => { if (fn) fn(ex); put(s); await page.evaluate(() => window.__cb.refresh()); await page.waitForFunction(() => !document.body.classList.contains('is-loading')); await page.waitForTimeout(80) }
    const st = () => page.evaluate(() => window.__cb.tv.state())
    const go = async (id) => { await page.evaluate((x) => window.__cb.tv.go(x), id); await page.waitForTimeout(500) }
    const open = async () => { await page.locator('#journalTvOpen').click(); await page.locator('#journalTv').waitFor() }
    const later = (key) => (x) => { x.snapshot.changes.push(example().snapshot.changes.find((c) => c.key === key)) }
    return { ...p, net, ex, put, update, state: st, go, open, later }
  }
  // 글이 화면이나 제 자리 밖으로 나가지 않는지 — 사진을 찍을 때마다 본다
  const fits = async (page, tag) => problems.push(...await page.evaluate((tag) => [...document.querySelectorAll('#journalTv :is(h1, p, b, button, time, em, li)')].filter((n) => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden' && !n.closest('.out, .tv-read')).flatMap((n) => {
    const r = n.getBoundingClientRect(), o = []
    if (r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1) o.push(tag + ' 화면 밖: ' + n.textContent.slice(0, 30))
    if (n.scrollWidth > n.clientWidth + 2 && getComputedStyle(n).display !== 'inline') o.push(tag + ' 잘림: ' + n.textContent.slice(0, 30))
    return o
  }), tag))
  const snap = async (page, name) => { await page.evaluate(() => document.getElementById('journalTv').classList.remove('hot')); await page.waitForTimeout(350); await fits(page, name); await shot(page, name + '.png') }
  const imgs = (page) => page.waitForFunction(() => [...document.querySelectorAll('.tv-slide:not(.out) img')].every((n) => n.complete))

  await check('TV 모드 — 저널에서 켜면 큰 소식부터 차례로 · 저절로 넘어감 · 한 바퀴 뒤 새 소식이 맨 앞 · 새 소식이 없으면 처음부터 · 끝내면 저널로', async () => {
    const { ctx, page, state, open, go, update, later } = await start('flow')
    const round = async () => { for (let k = 0; k < 20 && (await state()).id !== 'turn'; k++) { await page.keyboard.press('ArrowRight'); await page.waitForTimeout(60) } }
    assert.equal(await page.locator('#journalTv').count(), 0, '켜기 전에는 만들지 않음')
    await open()
    let s = await state()
    assert.deepEqual(s.ids.slice(0, 5), [TODO, LINK, SYNC, LOGIN, PHOTO], '사업 가치가 큰 것부터')
    assert.deepEqual(s.ids.slice(-2), ['asks', 'turn']); assert.ok(s.ids.includes('list:0'))
    assert.equal(s.id, TODO)
    assert.equal(await page.locator('[data-tv="ask"], [data-tv="sound"]').count(), 0, '회사 대시보드에는 AI CTO 가 없으니 묻기 단추도 없음')
    assert.match(await page.locator('.tv-slide h1').textContent(), /회의 녹음에서 할 일 뽑기/)
    assert.doesNotMatch(await page.locator('#journalTv').innerHTML(), /notes\/|A-1205|BV|점수/, '일의 표시 · 번호 · 점수는 보이지 않음')
    // 손대지 않아도 넘어간다 — 단추는 숨는다
    assert.equal(s.hot, true)
    await page.clock.runFor(6000); assert.equal((await state()).hot, false)
    await page.clock.runFor(26000); assert.equal((await state()).id, LINK, '영상 소식은 30초')
    await page.clock.runFor(15500); assert.equal((await state()).id, SYNC, '사진 소식은 15초')
    await page.waitForTimeout(500); assert.equal(await page.locator('.tv-slide').count(), 1)
    // 보는 중에 들어온 새 소식은 끼어들지 않고 한 바퀴 뒤에
    await update((x) => LATER.forEach((k) => later(k)(x)))
    s = await state(); assert.equal(s.id, SYNC); assert.equal(s.waiting, 2); assert.ok(!s.ids.includes(CAL))
    assert.match(await page.locator('.tv-next em').textContent(), /새 소식 2개/)
    await round() // 남은 소식을 하나씩 넘겨 한 바퀴를 마친다
    await page.waitForTimeout(500); assert.match(await page.locator('.tv-slide:not(.out) h1').textContent(), /새 소식 2개가 들어왔어요/)
    await page.clock.runFor(6500)
    s = await state(); assert.equal(s.id, CAL); assert.equal(s.waiting, 0); assert.equal(await page.locator('.tv-tag em.new').textContent(), '새 소식')
    assert.deepEqual(s.ids.slice(0, 3), [CAL, PRINT, TODO], '점수가 가장 낮은 새 소식도 맨 앞, 그 뒤로 큰 소식')
    await round(); await page.waitForTimeout(500); assert.match(await page.locator('.tv-slide:not(.out) h1').textContent(), /모두 보여 드렸어요/)
    await page.clock.runFor(6500); assert.equal((await state()).id, TODO, '이미 본 것은 다시 큰 소식부터')
    await page.keyboard.press('Escape')
    assert.equal((await state()).on, false); assert.equal(await page.locator('#journalTv').isVisible(), false)
    await page.waitForFunction(() => document.activeElement.id === 'journalTvOpen', null, { timeout: 5000 }) // 켰던 단추로
    // 뒤로 가기로도 끝난다
    await open(); await page.goBack(); await page.waitForFunction(() => !window.__cb.tv.state().on); await boardReady(page)
    await ctx.close()
  })

  await check('TV 모드 — 멈춤 · 앞뒤 · 자세히를 보고 돌아오면 보던 소식의 남은 만큼부터 · 리모컨 · 열어 둔 채 자리를 뜨면 방송으로', async () => {
    const { ctx, page, state, open, go } = await start('cut')
    await open(); await go(LINK)
    await page.keyboard.press(' '); assert.equal((await state()).held, true)
    await page.clock.runFor(60000); assert.equal((await state()).id, LINK, '멈춘 동안 넘어가지 않음')
    await page.keyboard.press(' ')
    await page.keyboard.press('ArrowRight'); assert.equal((await state()).id, SYNC); await page.keyboard.press('ArrowLeft'); assert.equal((await state()).id, LINK)
    await page.clock.runFor(4000)
    const a = await state()
    await page.keyboard.press('ArrowDown'); assert.equal((await state()).layer, 'detail')
    assert.equal(await page.locator('.tv-thumbs button').count(), 2); assert.match(await page.locator('.tv-log').textContent(), /반영됨/)
    await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight')
    assert.equal(await page.locator('.tv-thumbs button').nth(1).getAttribute('aria-pressed'), 'true')
    await page.clock.runFor(30000)
    await page.keyboard.press('Escape')
    const b = await state(); assert.equal(b.id, LINK); assert.equal(b.layer, ''); assert.ok(a.left - b.left < 1500 && b.left > 4000, a.left + ' → ' + b.left)
    // 멈춰 두고 본 것이면 멈춘 채로 돌아온다
    await page.keyboard.press(' '); await page.keyboard.press('ArrowDown'); await page.keyboard.press('Escape'); assert.equal((await state()).held, true); await page.keyboard.press(' ')
    // 리모컨: 확인을 누르면 단추 줄, 오른쪽으로 옮겨 자세히
    await page.keyboard.press('Enter'); await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight')
    assert.equal(await page.evaluate(() => document.activeElement.dataset.tv), 'more')
    await page.keyboard.press('Enter'); assert.equal((await state()).layer, 'detail')
    // 자세히를 연 채 2분이 지나면 스스로 돌아간다
    await page.clock.runFor(119000); assert.equal((await state()).layer, 'detail'); await page.clock.runFor(2000); assert.equal((await state()).layer, ''); assert.equal((await state()).held, false)
    await page.clock.runFor(16000); assert.notEqual((await state()).id, LINK, '방송이 이어짐')
    await ctx.close()
  })

  await check('TV 모드 — 영상은 정말 돌 때만 보임 · 막힌 영상은 대표 그림 · 그림을 못 받으면 글만 · 휴대폰 사진은 두 장 나란히 · 움직임 줄이기', async () => {
    const { ctx, page, net, open, go, update } = await start('media')
    await open(); await page.locator('.tv-film.on').waitFor(); await page.waitForTimeout(500)
    const f = page.frames().find((x) => /youtube-nocookie/.test(x.url()))
    assert.match(f.url(), /mute=1/); assert.match(f.url(), /autoplay=1/)
    await page.keyboard.press(' '); await page.waitForTimeout(100)
    assert.equal(await f.evaluate(() => window.got.at(-1)), 'pauseVideo'); await page.keyboard.press(' ')
    await go(SYNC); await page.locator('.tv-media.two').waitFor(); assert.equal(await page.locator('.tv-slide:not(.out) .tv-pic:visible').count(), 2)
    await go(LINK); await imgs(page); assert.equal(await page.locator('.tv-slide:not(.out) .tv-pic').count(), 1, '가로 사진은 한 장')
    net.noVideo = true; await go(TODO); await imgs(page); await page.waitForTimeout(400)
    assert.equal(await page.locator('.tv-film.on').count(), 0); assert.equal(await page.locator('.tv-slide:not(.out) .is-video img').isVisible(), true)
    net.fail.add('shotTrash009'); await update((x) => { x.snapshot.changes.find((c) => c.key === LINK).news.items.forEach((i) => { if (i.kind === '사진') i.ref = 'shotTrash009' }) })
    await go('turn'); await page.evaluate(() => window.__cb.tv.step(1)); await go(LINK)
    await page.locator('.tv-slide:not(.out).plain').waitFor(); assert.match(await page.locator('.tv-slide:not(.out) h1').textContent(), /링크로 보내기/)
    await ctx.close()
    const m = await start('still', { reducedMotion: 'reduce' }); await m.open()
    assert.equal(await m.page.locator('.tv-film').count(), 0)
    assert.equal(await m.page.evaluate(() => document.querySelector('.tv').getAnimations({ subtree: true }).filter((a) => a.playState === 'running').length), 0)
    await m.page.clock.runFor(16000); assert.equal((await m.state()).id, LINK, '움직임을 줄여도 넘어감'); await m.ctx.close()
  })

  await check('TV 모드 — 비공개 일은 글 · 사진 · 묶음 · 승인 요청 어디에도 없음 · 틀어 둔 사이 비공개가 되면 곧바로 빠짐', async () => {
    const hide = (key) => (x) => { x.snapshot.changes.find((c) => c.key === key).news = { private: true, items: [] } }
    const { ctx, page, net, state, open, go, update } = await start('private', {}, (x) => { x.snapshot.changes.push(...example().snapshot.changes.filter((c) => LATER.includes(c.key))); hide(SYNC)(x); hide(TRASH)(x); const a = x.asks.find((r) => r[0] === 'A-1205-12'); a[18] = JSON.stringify({ ...JSON.parse(a[18]), private: true }) })
    await open()
    let seen = ''
    for (const id of (await state()).ids) { await go(id); seen += await page.locator('#journalTv').textContent(); if (id.includes('/')) { await page.keyboard.press('ArrowDown'); seen += await page.locator('.tv-layer').textContent(); await page.keyboard.press('Escape') } }
    for (const t of ['오프라인', '두 기기에서', '되살리기', '휴지통을', '며칠 동안 열어']) assert.ok(!seen.includes(t), t)
    assert.match(seen, /단축키 도움말을 어디에/, '공개 물음은 그대로')
    assert.deepEqual(net.asked.filter((x) => /shotSync|shotTrash001/.test(x || '')).filter((x) => /Sync/.test(x)), [], '비공개 사진은 받지도 않음')
    // 보고 있던 소식이 비공개가 되면 — 자세히를 보던 중이어도 — 다음 차례를 기다리지 않고 뺀다
    await go(LINK); await page.keyboard.press('ArrowDown'); await update(hide(LINK))
    const s = await state(); assert.equal(s.layer, ''); assert.ok(!s.ids.includes(LINK)); assert.notEqual(s.id, LINK)
    assert.equal(await page.locator('.tv-slide').count(), 1, '흐려지는 동안에도 남지 않음'); assert.doesNotMatch(await page.locator('#journalTv').innerHTML(), /링크로 보내기|shotShare/)
    // 묶음 속 한 줄만 비공개가 되어도
    await go('list:0'); const row = await page.locator('.tv-slide:not(.out) .tv-rows b').first().textContent()
    await update((x) => { x.snapshot.changes.find((c) => c.title === row).news = { private: true, items: [] } })
    assert.ok(!(await page.locator('#journalTv').textContent()).includes(row), row)
    await update((x) => { x.snapshot.changes.forEach((c) => { c.news = { private: true, items: [] } }) })
    assert.deepEqual((await state()).ids, []); assert.match(await page.locator('#journalTv').textContent(), /아직 보여 드릴 소식이 없어요/)
    await snap(page, 'tv-1280-none')
    await update((x) => { x.snapshot.changes.find((c) => c.key === TODO).news = example().snapshot.changes.find((c) => c.key === TODO).news })
    assert.equal((await state()).id, TODO, '소식이 올라오면 저절로 시작')
    await ctx.close()
  })

  await check('TV 모드 — 의견 모으기가 꺼져 있어도 켜져 있어도 같은 방송 · 남긴 의견과 이름은 나오지 않음', async () => {
    const on = { contract: '1.47' }
    const lap = async ({ page, state }) => {
      const texts = [], n = (await state()).ids.length
      for (let k = 0; k < n + 2; k++) { texts.push(await page.locator('.tv-slide:not(.out)').innerText()); if ((await state()).id === 'turn') break; await page.keyboard.press('ArrowRight'); await page.waitForTimeout(60) }
      assert.ok(texts.length >= n && texts.every((t) => t.trim().length > 3), '빈 화면 없음'); return texts.join(' ')
    }
    const a = await start('talk-off', {}, null, null, on)
    assert.equal(await a.page.evaluate(() => window.__cb.state.talk.on), false)
    await a.open(); const ids = (await a.state()).ids; assert.ok(ids.length > 6 && ids.includes('asks'), '꺼져 있어도 비지 않음')
    const off = await lap(a); await a.ctx.close()
    const b = await start('talk-on', {}, (x) => { x.talk = talkExample(NOW).talk }, null, on), page = b.page
    assert.equal(await page.evaluate(() => window.__cb.state.talk.on), true); assert.ok(await page.locator('#journal .tk, .tk').count(), '저널에는 반응 줄이 있음')
    await b.open(); assert.deepEqual((await b.state()).ids, ids, '의견은 차례를 바꾸지 않음')
    assert.equal(await lap(b), off)
    assert.doesNotMatch(await page.locator('#journalTv').innerHTML(), /서준|민지|접어 주세요|O-1205/); assert.equal(await page.locator('#journalTv .tk').count(), 0)
    await b.update((x) => { delete x.talk }, on) // 틀어 둔 사이에 꺼도
    assert.equal(await page.evaluate(() => window.__cb.state.talk.on), false); assert.equal((await b.state()).on, true)
    assert.ok((await page.locator('.tv-slide:not(.out)').innerText()).trim().length > 3)
    await b.ctx.close()
  })

  await check('TV 모드 — 소식을 못 읽으면 띠 · 권한이 없으면 가림 · 로그인 시간이 끝나면 가리고 다시 로그인하면 보던 소식부터 · 팝업을 허용한 브라우저는 저절로 이어짐', async () => {
    const { ctx, page, st, state, open, go, update } = await start('health', {}, null, 'window.__gisSilent = "popup_failed_to_open"')
    await open(); await go(LINK)
    st.sheets403 = true
    await page.evaluate(() => window.__cb.refresh()); await page.locator('.tv-full').waitFor()
    assert.match(await page.locator('.tv-full').textContent(), /이 계정으로는 소식을 볼 수 없어요/); assert.equal(await page.locator('.tv-slide').isVisible(), true)
    await snap(page, 'tv-1280-denied')
    st.sheets403 = false; await update(); await page.locator('.tv-full').waitFor({ state: 'hidden' }); assert.equal((await state()).id, LINK)
    await update((x) => x, { collectedAt: iso(NOW - 40 * 60000) })
    assert.match(await page.locator('.tv-warn').textContent(), /까지 받은 소식이에요/); await snap(page, 'tv-1280-stale')
    // 한 시간이 지나 로그인이 끝남
    await go(LINK); await page.keyboard.press(' ')
    await page.evaluate(() => { const a = JSON.parse(localStorage.getItem('cb-auth')); window.__exp = a.exp - Date.now() })
    await page.clock.fastForward(61 * 60000); await page.clock.runFor(61000)
    await page.locator('.tv-full [data-tv="signin"]').waitFor()
    assert.match(await page.locator('.tv-full').textContent(), /로그인 시간이 지나 소식을 가렸어요/); await snap(page, 'tv-1280-signin')
    await page.keyboard.press('Enter'); await page.clock.runFor(200)
    await page.waitForFunction(() => !document.querySelector('.tv-full:not([hidden])'))
    assert.equal((await state()).id, LINK); assert.equal((await state()).on, true)
    await ctx.close()
    const q = await start('silent'); await q.open()
    await q.page.clock.fastForward(61 * 60000)
    for (let k = 0; k < 6; k++) { await q.page.clock.runFor(20000); await q.page.waitForTimeout(120) }
    assert.equal(await q.page.locator('.tv-full:visible').count(), 0); assert.equal((await q.state()).on, true)
    assert.ok(await q.page.evaluate(() => JSON.parse(localStorage.getItem('cb-auth')).exp > Date.now()), '새 토큰')
    await q.ctx.close()
  })

  await check('TV 모드 — 소식 하나가 잘못되어도 넘어감 · 새 판이 나오면 한 바퀴 끝에서 스스로 다시 열고 이어서 틂', async () => {
    const { ctx, page, state, open, go } = await start('heal', {}, null, 'window.CB_BUILD_MS = 60000')
    let build = ''
    await ctx.route(/version\.json/, (r) => (build ? r.fulfill({ json: { build } }) : r.fallback()))
    await open(); await go(LINK)
    await page.evaluate(() => { const n = document.querySelector('.tv-stage'), f = n.append.bind(n); let k = 0; n.append = (x) => { if (k++ === 0) throw new Error('시험: 그리다 잘못됨'); f(x) } })
    const bad = problems.length
    await page.clock.runFor(15500); await page.waitForTimeout(50); await page.clock.runFor(2500)
    problems.splice(bad) // 일부러 낸 오류
    assert.ok(![LINK].includes((await state()).id), (await state()).id)
    build = 'next-build'; await page.clock.runFor(61000); await page.waitForTimeout(200)
    assert.equal((await state()).on, true, '보던 중에는 다시 열지 않음')
    await go('turn'); await Promise.all([page.waitForNavigation(), page.clock.runFor(6500)])
    await boardReady(page); await page.waitForFunction(() => window.__cb && window.__cb.tv && window.__cb.tv.state().on)
    assert.equal(await page.locator('#journalTv').isVisible(), true)
    // 끝낸 뒤에 다시 열면 저널부터
    await page.keyboard.press('Escape'); await page.reload(); await boardReady(page); assert.equal((await state()).on, false)
    await ctx.close()
  })

  await check('TV 모드 — 사흘을 켜 둔 것만큼 시간을 돌려도 화면 조각 · 듣는 것 · 메모리가 늘지 않고 계속 넘어감', async () => {
    const { ctx, page, ex, put, state, open } = await start('long')
    const cdp = await ctx.newCDPSession(page); await cdp.send('Performance.enable')
    const count = async () => { await cdp.send('HeapProfiler.collectGarbage'); await cdp.send('HeapProfiler.collectGarbage'); const m = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value])); return { nodes: m.Nodes, listeners: m.JSEventListeners, heap: Math.round(m.JSHeapUsedSize / 1e5) / 10, frames: m.Frames } }
    await page.evaluate(() => { window.__shown = 0; new MutationObserver((l) => l.forEach((r) => r.addedNodes.forEach((n) => { if (n.classList && n.classList.contains('tv-slide')) window.__shown++ }))).observe(document.body, { subtree: true, childList: true }) })
    await open()
    const HOURS = +process.env.TV_HOURS || 72, at = []
    for (let k = 1; k <= HOURS; k++) {
      // 한 시간마다 새 소식 하나 — 있던 일의 소식이 새것으로 바뀐다
      const now = NOW + k * 3600000, c = ex.snapshot.changes.find((x) => x.key === [LINK, PHOTO, LOGIN][k % 3])
      c.news = { items: [{ at: iso(now), kind: '단계', stage: k % 2 ? '반영됨' : '검수 대기' }, { at: iso(now - 60000), kind: '사진', ref: 'hourpicture' + String(k).padStart(3, '0'), name: k + '시간째.png' }] }
      put({ collectedAt: iso(now) })
      for (let m = 0; m < 6; m++) { await page.clock.runFor(600000); await page.waitForTimeout(15) }
      if (k === 6 || k === HOURS) { await page.waitForTimeout(500); at.push({ hour: k, shown: await page.evaluate(() => window.__shown), aired: await page.evaluate(() => JSON.parse(localStorage.getItem('change-board-tv')).aired.length), ...await count() }) }
    }
    console.log('  TV 모드 오래 켜 두기:', JSON.stringify(at))
    const [a, b] = at, s = await state()
    assert.equal(s.on, true); assert.ok(b.shown > a.shown * HOURS / 6 * .9, '끝까지 넘어감')
    assert.ok(b.nodes < a.nodes * 1.15 + 500, 'DOM ' + a.nodes + ' → ' + b.nodes); assert.ok(b.listeners < a.listeners * 1.15 + 200, '듣는 것 ' + a.listeners + ' → ' + b.listeners)
    assert.ok(b.heap < a.heap * 1.25 + 5, 'MB ' + a.heap + ' → ' + b.heap); assert.ok(b.aired < 500)
    const i = s.i; await page.clock.runFor(31000); assert.notEqual((await state()).i, i)
    await ctx.close()
  })

  for (const [w, hgt] of [[1920, 1080], [1280, 720]]) {
    await check('TV 모드 — 화면 ' + w + '×' + hgt + ' 에서 글이 넘치거나 잘리지 않음', async () => {
      const p = await start('w' + w, { viewport: { width: w, height: hgt } })
      const { ctx, page, state, open, go } = p
      await shot(page, 'tv-' + w + '-journal.png')
      await open(); await page.locator('.tv-film.on').waitFor(); await page.waitForTimeout(700); await snap(page, 'tv-' + w + '-video')
      for (const [id, n] of [[LINK, 'picture'], [SYNC, 'phones'], [LOGIN, 'words'], [PHOTO, 'photo'], ['list:0', 'list'], ['asks', 'asks'], ['turn', 'turn']]) { await go(id); await imgs(page); await page.waitForTimeout(150); await snap(page, 'tv-' + w + '-' + n) }
      // 제목이 아주 길어도 자리 밖으로 나가지 않는다
      const name = (n) => (x) => { x.snapshot.changes.filter((c) => [LINK, LOGIN].includes(c.key)).forEach((c) => { c.title = '노트를 받는 사람마다 볼 수 있는 기간과 고칠 수 있는 범위를 따로 정해 링크로 보내고 언제 열어 봤는지 확인하기 '.repeat(n).trim() }) }
      const { update } = p; for (const [n, tag] of [[1, 'long'], [3, 'longest']]) { await update(name(n)); await page.evaluate(() => window.__cb.tv.close()); await page.waitForTimeout(300); await open(); for (const id of [LINK, LOGIN]) { await go(id); await imgs(page); await page.waitForTimeout(150); await snap(page, 'tv-' + w + '-' + tag + (id === LINK ? '-pic' : '-words')) } }
      await go(LINK); await page.keyboard.press(' '); await page.waitForTimeout(300); await fits(page, w + ' 멈춤'); await shot(page, 'tv-' + w + '-held.png')
      await page.keyboard.press('ArrowDown'); await page.waitForTimeout(500); await fits(page, w + ' 자세히'); await shot(page, 'tv-' + w + '-detail.png')
      await page.keyboard.press('Escape'); await go(TODO); await page.keyboard.press('ArrowDown'); await page.waitForTimeout(600); await shot(page, 'tv-' + w + '-detail-video.png')
      assert.equal((await state()).layer, 'detail'); await ctx.close()
    })
  }
  await check('TV 모드 — 휴대폰 390 · 밀어서 넘기기 · 옆으로 넘치지 않음', async () => {
    const { ctx, page, state, open, go } = await start('390', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
    await page.locator('#journalOpen').tap(); await page.waitForTimeout(400); await open(); await go(LINK); await imgs(page)
    await page.evaluate(() => { const n = document.querySelector('.tv-stage'), t = (x) => new Touch({ identifier: 1, target: n, clientX: x, clientY: 300 }), f = (k, x) => n.dispatchEvent(new TouchEvent(k, { bubbles: true, touches: k === 'touchend' ? [] : [t(x)], changedTouches: [t(x)] })); f('touchstart', 300); f('touchend', 120) })
    assert.equal((await state()).id, SYNC); await go(LINK); await imgs(page)
    await page.evaluate(() => window.__cb.tv.pause()); await page.waitForTimeout(300); await fits(page, '390'); await noOverflow(page, 'tv-390'); await shot(page, 'tv-390-picture.png')
    await page.locator('[data-tv="more"]').tap(); await page.waitForTimeout(400); await noOverflow(page, 'tv-390-detail'); await shot(page, 'tv-390-detail.png')
    await ctx.close()
  })
}
