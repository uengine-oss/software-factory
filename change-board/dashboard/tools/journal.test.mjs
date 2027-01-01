// (2026-12-30 dashboard-journal-panel) 저널 패널 — test.mjs 가 끝에서 부른다(가짜 Google · 지어낸 시트와 그림).
//   ONLY='저널' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 새것이 맨 위 · 갈래 · 읽던 자리와 「새 소식 N개」 · 접기와 기억 · 접었을 때의 수 · 그림은 크게 보기, 나머지는 카드 · 답 · 승인 요청으로 · 그림 없음 · 못 받음 · 글 없음 ·
// 같은 것을 두 번 올리지 않음 · 비공개 · 거르기 · 옛 시트 · 휴대폰 390 손잡이 · 밀기 · 뒤로 가기 · 폭 820 · 1100 · 1440.
import assert from 'node:assert/strict'
import { effortExample } from './effort.test.mjs'
import { picture } from './pics.test.mjs'

const SYNC = 'notes/offline-sync', TRASH = 'notes/add-trash-bin', KEYS = 'notes/keyboard-shortcuts', DARK = 'notes/dark-theme-tokens', INDEX = 'notes/search-index-rebuild', GUIDE = 'book/onboarding-guide', TAGS = 'notes/tag-colors', EMOJI = 'notes/emoji-reactions'
const P = (n) => 'mockpicture0' + n
export function journalExample(now) {
  const ex = effortExample(now), at = (m) => new Date(now - m * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const shot = (m, id, name, group) => ({ at: at(m), kind: '사진', ref: id, name, ...(group ? { group } : {}) }), stage = (m, s) => ({ at: at(m), kind: '단계', stage: s }), res = (m, ref, name) => ({ at: at(m), kind: '결과물', ref, name })
  const news = {
    [KEYS]: [shot(3, P(1), '도움말 창 1280.png')],
    [TRASH]: [res(8, '영상:yt:demoVideo01', '데모'), stage(6, '검수 대기'), stage(60 * 27, '병합 실패')],
    [SYNC]: [shot(35, P(2), '겹친 글 견주기.png', P(1)), shot(37, P(3), '알림 390.png', P(1)), shot(41, P(4), '고르기 390.png', P(1)), shot(50, P(5), '끝난 뒤 390.png', P(1)), shot(52, P(1), '목록 1280.png'), shot(60 * 20, P(1), '첫 화면.png', 'firstpicture01')],
    [INDEX]: [stage(75, '병합 실패')],
    [DARK]: [stage(60 * 5, '반영됨')],
    [GUIDE]: [stage(60 * 8, '검수 대기'), res(60 * 8 + 5, '문서:document:guidefolder01', '안내서 초안')],
    [TAGS]: [stage(60 * 26, 'spec 검토')],
    [EMOJI]: [stage(60 * 50, '버림')],
  }
  for (const c of ex.snapshot.changes) c.news = { items: news[c.key] || [] }
  return ex
}

export async function journalTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  let made = null
  const example = () => { made = made || JSON.stringify(journalExample(NOW)); return JSON.parse(made) }
  const start = async (tag, ctxOpt = {}, edit, init) => {
    const p = await newPage('journal-' + tag, { viewport: { width: 1440, height: 900 }, ...ctxOpt }, {}, init)
    const net = { fail: new Set() }
    await p.ctx.route(/^https:\/\/drive\.google\.com\//, (r) => {
      const u = new URL(r.request().url()), id = u.searchParams.get('id')
      if (!id) return r.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>드라이브</title>' })
      if (net.fail.has(id)) return r.fulfill({ status: 403, body: '' })
      r.fulfill({ status: 200, contentType: 'image/svg+xml', body: picture(id, +(u.searchParams.get('sz') || 'w0').slice(1)) })
    })
    const ex = example()
    if (edit) edit(ex)
    p.st.book = toSheet(ex, { contract: '1.44' })
    await signIn(p.page); await boardReady(p.page); await hideToast(p.page)
    // 시트를 고쳐 다시 읽는다 — 저절로 읽는 것과 같은 길
    const update = async (fn) => { fn(ex); p.st.book = toSheet(ex, { contract: '1.44' }); const n = p.st.gets; await p.page.evaluate(() => window.__cb.refresh()); await p.page.waitForFunction(() => !document.body.classList.contains('is-loading')); assert.ok(p.st.gets > n); await p.page.waitForTimeout(80) }
    const addShot = (key, id, min = 0, name = '새 화면.png') => (x) => x.snapshot.changes.find((c) => c.key === key).news.items.unshift({ at: new Date(NOW - min * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00', kind: '사진', ref: id, name })
    return { ...p, net, ex, update, addShot }
  }
  const post = (page, id) => page.locator(`.jr-post[data-journal="${id}"]`)
  const ids = (page) => page.$$eval('.jr-post', (n) => n.map((x) => x.dataset.journal))
  const state = (page) => page.evaluate(() => window.__cb.journal.state())
  const imagesIn = (page) => page.waitForFunction(() => { const b = document.querySelector('.jr-list').getBoundingClientRect(); return [...document.querySelectorAll('.jr-list img')].filter((n) => n.offsetParent && n.getBoundingClientRect().top < b.bottom).every((n) => n.complete) })

  await check('저널 — 보드 왼쪽에 떠 있고 새것이 맨 위 · 갈래 · 사진은 한 글로 묶음 · 새 화면 · 데모 · 진행 · 답 · 정할 것', async () => {
    const { ctx, page } = await start('open')
    await imagesIn(page)
    const times = await page.$$eval('.jr-post .jr-when', (n) => n.map((x) => +x.dataset.t))
    assert.deepEqual(times, times.slice().sort((a, b) => b - a))
    assert.equal((await ids(page))[0], 'p:' + KEYS + ':' + P(1))
    const kinds = Object.fromEntries(await page.$$eval('.jr-post', (n) => n.map((x) => [x.dataset.journal.replace(/:\d{10,}(:\w+)?$/, ''), x.dataset.kind])))
    assert.equal(kinds['s:' + TRASH + ':검수 대기'], 'review')
    assert.equal(kinds['r:' + TRASH + ':yt:demoVideo01'], 'result')
    assert.equal(kinds['s:' + DARK + ':반영됨'], 'done')
    assert.equal(kinds['s:' + INDEX + ':병합 실패'], 'fail')
    assert.equal(kinds['n:' + SYNC + ':change'], 'turn'); assert.equal(kinds['n:notes/share-link-expiry:blocked'], 'blocked')
    assert.equal(kinds['a:A-1205-12'], 'ask'); assert.equal(kinds['a:A-1205-10'], 'picked')
    assert.equal(kinds['a:A-1204-01'], undefined, '취소한 물음은 싣지 않음')
    assert.equal(kinds['q:Q-1205-02:2026-12-05T20:55:00+09:00'], 'answer')
    assert.ok(!Object.keys(kinds).some((k) => /Q-1205-0[34]/.test(k)), '답하지 않은 질문은 싣지 않음')
    // 한 시간 안에 이어 올린 다섯 장은 글 하나(네 장 + 1), 하루 전 것은 따로
    const g = post(page, 'p:' + SYNC + ':' + P(1))
    assert.match(await g.locator('.jr-text').textContent(), /5장/)
    assert.equal(await g.locator('.jr-pic:visible').count(), 4); assert.equal(await g.locator('.jr-plus').textContent(), '+1')
    assert.equal(await post(page, 'p:' + SYNC + ':firstpicture01').count(), 1)
    // 보드는 패널과 겹치지 않는다
    const a = await page.locator('#journal').boundingBox(), b = await page.locator('#board').boundingBox()
    assert.ok(a.x === 0 && b.x >= a.x + a.width, JSON.stringify([a, b]))
    assert.equal(await page.locator('.jr .btn.primary, .jr textarea, .jr input').count(), 0, '읽는 곳 — 답하기 · Accept 없음')
    await noOverflow(page, 'journal-1440')
    await shot(page, 'journal-1440-open.png')
    await ctx.close()
  })

  await check('저널 — 접으면 띠에 새 글 수, 다시 열면 사라짐 · 접은 것은 다시 들어와도 그대로', async () => {
    const { ctx, page, update, addShot } = await start('fold')
    const box0 = await page.locator('#board').boundingBox()
    await page.locator('#journalClose').click()
    assert.equal(await page.locator('#journal').isVisible(), false)
    assert.ok((await page.locator('#board').boundingBox()).x < box0.x - 200, '접으면 보드가 넓어짐')
    assert.equal(await page.evaluate(() => document.activeElement.id), 'journalOpen')
    assert.equal(await page.locator('.jr-n').isVisible(), false, '방금 본 것은 새 글이 아님')
    await update(addShot(TRASH, P(3)))
    await update(addShot(DARK, P(4)))
    assert.equal(await page.locator('.jr-n').textContent(), '2')
    assert.match(await page.locator('#journalOpen').getAttribute('aria-label'), /안 읽은 소식 2개/)
    await noOverflow(page, 'journal-1440-fold')
    await shot(page, 'journal-1440-fold.png')
    await page.reload(); await boardReady(page); await page.locator('#journalOpen').waitFor()
    assert.equal(await page.locator('#journal').isVisible(), false, '접은 채로')
    assert.equal(await page.locator('.jr-n').textContent(), '2', '아직 안 본 수도 그대로')
    await page.locator('#journalOpen').click()
    assert.equal(await page.locator('.jr-post.is-new').count(), 2)
    assert.equal((await state(page)).unseen, 0)
    await page.reload(); await boardReady(page); await page.locator('#journal').waitFor()
    assert.equal(await page.locator('.jr-post.is-new').count(), 0)
    await ctx.close()
  })

  await check('저널 — 읽는 중에는 자리가 그대로이고 「새 소식 N개」 · 누르면 맨 위 · 맨 위를 보고 있으면 곧바로 · 되풀이 읽기에 겹치지 않음', async () => {
    const { ctx, page, update, addShot } = await start('read')
    await update(addShot(GUIDE, P(1)))
    assert.equal((await ids(page))[0], 'p:' + GUIDE + ':' + P(1), '맨 위를 보고 있으면 곧바로')
    assert.equal(await page.locator('.jr-new').isVisible(), false)
    const list = page.locator('.jr-list')
    await list.evaluate((n) => { n.scrollTop = 400 })
    const seen = () => page.evaluate(() => { const l = document.querySelector('.jr-list'), t = l.getBoundingClientRect().top, p = [...document.querySelectorAll('.jr-post')].find((n) => n.getBoundingClientRect().bottom > t); return [l.scrollTop, p.dataset.journal, Math.round(p.getBoundingClientRect().top)] })
    const before = await seen()
    await update(addShot(TAGS, P(2)))
    await update((x) => { addShot(DARK, P(3))(x); addShot(INDEX, P(4))(x) })
    assert.deepEqual(await seen(), before, '읽던 자리가 그대로')
    assert.equal(await page.locator('.jr-new').textContent(), '새 소식 3개 보기')
    await shot(page, 'journal-1440-new.png')
    await page.locator('.jr-new').click()
    assert.equal(await list.evaluate((n) => n.scrollTop), 0)
    assert.equal(await page.locator('.jr-post.is-new').count(), 3)
    assert.equal(await page.locator('.jr-new').isVisible(), false)
    const now = await ids(page)
    for (let i = 0; i < 3; i++) await update((x) => { x.snapshot.changes[0].dirty = i + 5 })
    assert.deepEqual(await ids(page), now)
    assert.equal(new Set(now).size, now.length)
    // 있던 묶음에 사진이 더 붙거나 물음에 답하면 — 글 번호는 그대로이고, 다시 새 소식이 되어 맨 위로 온다
    const G = 'p:' + SYNC + ':' + P(1), was = (await ids(page)).length
    await update((x) => { x.snapshot.changes.find((c) => c.key === SYNC).news.items.unshift({ at: new Date(NOW + 1000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00', kind: '사진', ref: 'latepicture01', group: P(1), name: '더 붙은 화면.png' }) })
    assert.equal((await ids(page))[0], G); assert.equal(await post(page, G).evaluate((n) => n.classList.contains('is-new')), true)
    await update((x) => { const a = x.asks.find((r) => r[0] === 'A-1205-03'); a[8] = '승인'; a[9] = new Date(NOW + 2000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00' })
    assert.equal(await post(page, 'a:A-1205-03').getAttribute('data-kind'), 'picked')
    assert.equal(await post(page, 'a:A-1205-03').evaluate((n) => n.classList.contains('is-new')), true)
    assert.equal((await ids(page)).length, was, '새 글이 생기지 않고 있던 글이 바뀜')
    // 손으로 맨 위로 돌아와도 올라온다
    await list.evaluate((n) => { n.scrollTop = 300 }); await update(addShot(SYNC, P(5), -1, '또 새 화면.png'))
    assert.equal(await page.locator('.jr-new').textContent(), '새 소식 1개 보기')
    await list.evaluate((n) => { n.scrollTop = 0 })
    await page.waitForFunction((id) => document.querySelector('.jr-post').dataset.journal === id, 'p:' + SYNC + ':' + P(5))
    await ctx.close()
  })

  await check('저널 — 그림을 누르면 크게 보기(묶음 모두), 나머지를 누르면 카드 · 답 · 승인 요청으로 · 영상은 새 탭', async () => {
    const { ctx, page } = await start('go')
    const g = post(page, 'p:' + SYNC + ':' + P(1))
    await g.scrollIntoViewIfNeeded()
    await g.locator('.jr-pic').nth(1).click()
    await page.waitForFunction(() => { const s = window.__cb.pics.state(); return s && s.i === 1 && s.n === 5 && s.show === 'full' })
    assert.equal(await page.locator('#drawer').isVisible(), false, '그림은 카드를 열지 않음')
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('#picView').open)
    // 글과 여백 — 제목이 아닌 곳을 눌러도 카드
    await g.locator('.jr-text').click({ force: true })
    await page.locator('#drawer').waitFor()
    assert.match(page.url(), /open=notes%2Foffline-sync/)
    await page.keyboard.press('Escape'); await page.locator('#drawer').waitFor({ state: 'hidden' })
    const v = post(page, 'r:' + TRASH + ':yt:demoVideo01')
    await v.scrollIntoViewIfNeeded()
    const [tab] = await Promise.all([ctx.waitForEvent('page'), v.locator('.jr-video').click()])
    assert.equal(tab.url(), 'https://www.youtube.com/watch?v=demoVideo01'); await tab.close()
    const ask = post(page, 'a:A-1205-12')
    await ask.scrollIntoViewIfNeeded(); await ask.locator('.jr-go').click()
    await page.locator('#asksView .q-card[data-ask="A-1205-12"].flash').waitFor()
    assert.equal(await page.locator('#journal').isVisible(), true, '칸을 바꿔도 저널은 그대로')
    const qa = page.locator('.jr-post[data-journal^="q:Q-1205-01"]')
    await qa.scrollIntoViewIfNeeded(); await qa.locator('.jr-go').focus(); await page.keyboard.press('Enter')
    await page.locator('#qaView .qa[data-qa="Q-1205-01"].flash').waitFor()
    await ctx.close()
  })

  await check('저널 — 그림이 없거나 못 받아도 글은 그대로 · 글이 없을 때 · 소식 칸이 없는 옛 시트에서는 패널 없음', async () => {
    const { ctx, page, net } = await start('lost', {}, null, 'localStorage.removeItem("change-board-journal")')
    net.fail.add(P(1))
    await page.reload(); await boardReady(page)
    const lost = post(page, 'p:' + KEYS + ':' + P(1))
    await lost.locator('.jr-pic.is-lost').waitFor()
    assert.ok((await lost.locator('.jr-pic').boundingBox()).height < 60, '빈 상자를 크게 남기지 않음')
    assert.equal(await post(page, 'a:A-1205-12').locator('.jr-pics, .jr-video').count(), 0)
    await shot(page, 'journal-1440-lost.png')
    await ctx.close()
    const e = await start('empty', {}, (x) => { x.asks = []; x.qa = []; x.snapshot.changes.forEach((c) => { c.news = { items: [] }; c.progress = null }); x.snapshot.changes[0].news = { items: [{ at: '때 모름', kind: '사진', ref: P(1), name: 'x.png' }, { at: '2026-10-01T10:00:00+09:00', kind: '단계', stage: '반영됨' }] } })
    assert.equal(await e.page.locator('.jr-post').count(), 0, '때를 모르거나 두 주가 지난 것은 싣지 않음')
    assert.match(await e.page.locator('.jr-empty').textContent(), /최근 14일 동안 소식이 없어요/)
    await e.ctx.close()
    const o = await start('old', {}, (x) => x.snapshot.changes.forEach((c) => { delete c.news }))
    assert.equal(await o.page.locator('#journal, .jr-rail').count(), 0)
    assert.equal(await o.page.evaluate(() => getComputedStyle(document.body).paddingLeft), '0px')
    await o.ctx.close()
  })

  await check('저널 — 비공개 저장소의 일 · 비공개 물음 · 걸린 일을 모르는 물음은 싣지 않고, 읽는 중에 비공개가 되면 곧바로 뺀다', async () => {
    const hide = (x) => { x.snapshot.changes.find((c) => c.key === SYNC).news = { private: true, items: [] } }
    const { ctx, page } = await start('private', {}, (x) => {
      hide(x)
      const a = x.asks.find((r) => r[0] === 'A-1205-12'); a[18] = JSON.stringify({ ...JSON.parse(a[18]), private: true })
      x.asks.find((r) => r[0] === 'A-1205-13')[3] = 'gone/not-on-board'
      const q = x.qa.find((r) => r[0] === 'Q-1205-01'); q[14] = 'A-1205-12'
      x.qa.find((r) => r[0] === 'Q-1205-02')[13] = SYNC
      const lone = x.qa.find((r) => r[0] === 'Q-1205-02').slice(); lone[0] = 'Q-1205-09'; lone[13] = ''; lone[14] = 'A-1205-99'; x.qa.push(lone) // 걸린 물음을 찾을 수 없음
    })
    const all = (await ids(page)).join('\n') + await page.locator('#journal').innerHTML()
    assert.ok(!all.includes(SYNC), '비공개 저장소의 사진 · 계획 · 물음 · 시안 · 질문 모두')
    for (const id of ['A-1205-10', 'A-1205-11', 'A-1205-12', 'A-1205-13', 'Q-1205-01', 'Q-1205-02', 'Q-1205-09']) assert.ok(!all.includes(id), id)
    assert.ok(all.includes('A-1205-03'))
    await ctx.close()
    const b = await start('turned')
    await b.page.locator('.jr-list').evaluate((n) => { n.scrollTop = 300 })
    assert.ok((await b.page.locator('#journal').innerHTML()).includes(SYNC))
    await b.update(hide)
    assert.ok(!(await b.page.locator('#journal').innerHTML()).includes(SYNC))
    // 물음만 비공개가 되어도 그 글과 거기 걸린 답이 곧바로 빠진다
    await b.page.locator('.jr-list').evaluate((n) => { n.scrollTop = 300 })
    assert.ok((await ids(b.page)).includes('a:A-1205-03'))
    await b.update((x) => { const a = x.asks.find((r) => r[0] === 'A-1205-03'); a[18] = '{"v":1,"private":true}'; x.qa.find((r) => r[0] === 'Q-1205-01')[14] = 'A-1205-03' })
    assert.ok((await b.page.locator('.jr-list').evaluate((n) => n.scrollTop)) > 4, '맨 위로 가지 않은 채')
    assert.ok(!(await ids(b.page)).some((x) => /A-1205-03|Q-1205-01/.test(x)), (await ids(b.page)).join())
    await b.ctx.close()
  })

  await check('저널 — 보드의 거르기를 따름 · 지난 소식 더 보기', async () => {
    const { ctx, page } = await start('filter')
    const n = (await ids(page)).length
    await page.locator('#repoSel').selectOption('book')
    const some = await ids(page)
    assert.ok(some.length && some.length < n && some.every((x) => x.includes(':book/')), some.join())
    await page.locator('#query').fill('없는 낱말입니다')
    await page.locator('.jr-empty').waitFor()
    assert.match(await page.locator('.jr-empty').textContent(), /선택한 필터에 맞는 소식이 없어요/)
    await page.locator('#clearFilter').click()
    assert.equal((await ids(page)).length, n)
    assert.equal(await page.locator('.jr-post.is-new').count(), 0, '거르기를 바꿔도 새 글이 되지 않음')
    await ctx.close()
    // 같은 분에 알린 막힘 둘 — 글도 둘, 다시 읽어도 늘지 않고, 거르거나 비공개가 되면 모두 빠진다
    const BLOCK = 'notes/share-link-expiry', two = (x) => { const p = x.snapshot.changes.find((c) => c.key === BLOCK).progress.plan; p.history = p.history.concat([{ ...p.history.find((y) => y.kind === 'blocked'), text: '같은 분에 하나 더 막혔어요' }]) }
    const t = await start('twins', {}, two), twins = () => t.page.locator(`.jr-post[data-journal^="n:${BLOCK}:"]`).count()
    assert.equal(await twins(), 2)
    for (let i = 0; i < 3; i++) await t.update((x) => { x.snapshot.changes[0].dirty = i + 5; x.snapshot.changes.find((c) => c.key === TAGS).news.items.unshift({ at: new Date(NOW + i * 1000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00', kind: '사진', ref: P(1 + i), name: 'x.png' }) })
    assert.equal(await twins(), 2)
    await t.page.locator('#repoSel').selectOption('book'); assert.equal(await twins(), 0)
    await t.page.locator('#clearFilter').click(); assert.equal(await twins(), 2)
    await t.update((x) => { x.snapshot.changes.find((c) => c.key === BLOCK).news = { private: true, items: [] } })
    assert.equal(await twins(), 0)
    await t.ctx.close()
    const m = await start('more', {}, (x) => { x.snapshot.changes[0].news = { items: Array.from({ length: 60 }, (_, i) => ({ at: new Date(NOW - (i + 90) * 7200000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00', kind: '사진', ref: 'oldpicture' + String(i).padStart(3, '0'), name: i + '.png' })) } })
    assert.equal(await m.page.locator('.jr-post').count(), 40)
    await m.page.locator('.jr-more').click()
    assert.ok(await m.page.locator('.jr-post').count() > 40)
    await m.ctx.close()
    // 다른 저장소의 새 소식이 200개를 넘어도, 거르면 그 저장소의 오래된 소식이 나온다 · 본 글은 다시 열어도 새것이 아니다
    const lots = (x) => { x.snapshot.changes.find((c) => c.key === TRASH).news = { items: Array.from({ length: 1200 }, (_, i) => ({ at: new Date(NOW - i * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00', kind: '결과물', ref: '문서:document:manydoc' + String(i).padStart(5, '0'), name: '문서 ' + i })) } }
    const w = await start('many', {}, lots)
    assert.equal((await state(w.page)).ids.length, 200)
    await w.page.locator('#repoSel').selectOption('book')
    assert.ok((await ids(w.page)).includes('r:' + GUIDE + ':document:guidefolder01'), (await ids(w.page)).join())
    await w.page.locator('#clearFilter').click()
    await w.page.reload(); await boardReady(w.page); await w.page.locator('.jr-post').first().waitFor()
    assert.equal((await state(w.page)).unseen, 0); assert.equal(await w.page.locator('.jr-post.is-new').count(), 0)
    await w.ctx.close()
  })

  for (const scheme of ['light', 'dark']) {
    await check('저널 — 휴대폰 390(' + scheme + ') · 손잡이로 열고 밀어 닫음 · 뒤로 가기 · 카드를 닫으면 읽던 저널로 · 옆으로 넘치지 않음', async () => {
      const { ctx, page, update, addShot } = await start('390-' + scheme, { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, colorScheme: scheme })
      assert.equal(await page.locator('#journal').isVisible(), false, '휴대폰은 접힌 채 시작')
      await update(addShot(TRASH, P(3)))
      assert.equal(await page.locator('.jr-n').textContent(), '1')
      await noOverflow(page, 'journal-390')
      await shot(page, 'journal-390-' + scheme + '-handle.png')
      // 끌어서 열기
      const r = await page.locator('#journalOpen').boundingBox()
      await page.mouse.move(r.x + 10, r.y + 20); await page.mouse.down(); await page.mouse.move(r.x + 90, r.y + 22, { steps: 5 }); await page.mouse.up()
      await page.waitForFunction(() => window.__cb.journal.state().open)
      await page.waitForTimeout(350)
      assert.equal(await page.locator('#journal').isVisible(), true)
      await imagesIn(page); await noOverflow(page, 'journal-390-open')
      await shot(page, 'journal-390-' + scheme + '-open.png')
      // 카드는 저널 위에 — 닫으면 읽던 자리
      await page.locator('.jr-list').evaluate((n, id) => { n.querySelector(`[data-journal="${id}"]`).scrollIntoView({ block: 'center' }) }, 'p:' + SYNC + ':' + P(1))
      const top = await page.locator('.jr-list').evaluate((n) => n.scrollTop)
      await page.evaluate((id) => document.querySelector(`.jr-post[data-journal="${id}"] .jr-go`).click(), 'p:' + SYNC + ':' + P(1))
      await page.locator('#drawer').waitFor()
      await page.goBack(); await page.locator('#drawer').waitFor({ state: 'hidden' })
      assert.equal((await state(page)).open, true)
      assert.equal(await page.locator('.jr-list').evaluate((n) => n.scrollTop), top)
      await page.goBack()
      await page.waitForFunction(() => !window.__cb.journal.state().open)
      assert.equal(await page.locator('.app').evaluate((n) => n.inert), false)
      // 밀어 닫기 · 승인 요청으로 가면 저널은 치움
      await page.locator('#journalOpen').tap(); await page.waitForTimeout(350)
      await page.evaluate(() => { const n = document.querySelector('#journal'), t = (x) => new Touch({ identifier: 1, target: n, clientX: x, clientY: 300 }), f = (k, x) => n.dispatchEvent(new TouchEvent(k, { bubbles: true, touches: k === 'touchend' ? [] : [t(x)], changedTouches: [t(x)] })); f('touchstart', 300); f('touchmove', 250); f('touchmove', 150); f('touchend', 150) })
      await page.waitForFunction(() => !window.__cb.journal.state().open)
      await page.waitForTimeout(350)
      await page.locator('#journalOpen').tap(); await page.waitForTimeout(350)
      await page.evaluate(() => document.querySelector('.jr-post[data-journal="a:A-1205-12"] .jr-go').click())
      await page.locator('#asksView .q-card[data-ask="A-1205-12"]').waitFor()
      assert.equal((await state(page)).open, false)
      await page.waitForTimeout(300)
      assert.match(page.url(), /space=asks/)
      await ctx.close()
    })
  }

  await check('저널 — 폭 820 · 1100 · 1280 · 1920 에서 보드와 겹치거나 넘치지 않음 · 어두운 화면', async () => {
    for (const [w, scheme] of [[820, 'light'], [1100, 'light'], [1280, 'dark'], [1920, 'light']]) {
      const { ctx, page } = await start('w' + w, { viewport: { width: w, height: 860 }, colorScheme: scheme })
      assert.equal(await page.locator('#journal').isVisible(), w >= 1100, String(w))
      await noOverflow(page, 'journal-' + w)
      if (w >= 1100) { await imagesIn(page); const b = await page.locator('.app').boundingBox(); assert.ok(b.x >= 320) }
      await shot(page, 'journal-' + w + '-' + scheme + '.png')
      if (w === 1100) { // 창을 줄이면 접히고 다시 넓히면 돌아온다
        await page.setViewportSize({ width: 700, height: 860 }); await page.locator('#journalOpen').waitFor(); await page.waitForTimeout(350)
        assert.equal(await page.locator('#journal').isVisible(), false)
        await page.setViewportSize({ width: 1200, height: 860 }); await page.locator('#journal').waitFor()
      }
      await ctx.close()
    }
  })
}
