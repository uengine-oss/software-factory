// (2026-12-30 journal-votes-opinions) 저널의 반응 · 의견과 카드 피드백의 갈래 — test.mjs 가 끝에서 부른다(가짜 Google · 지어낸 사람과 글).
//   ONLY='반응 · 의견' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'
import { journalExample } from './journal.test.mjs'
import { picture } from './pics.test.mjs'
import { ASK_HEAD, queueDicts } from './example.mjs'

export const TALK_HEAD = ['종류', '번호', '글', 'change', '누가', '때', '내용', '갈래', 'AI 답', '상태', '누가 정하나', '자료']
const SYNC = 'notes/offline-sync', TRASH = 'notes/add-trash-bin', KEYS = 'notes/keyboard-shortcuts', GUIDE = 'book/onboarding-guide', DARK = 'notes/dark-theme-tokens'
const P = (n) => 'mockpicture0' + n
const POST = { shots: 'p:' + SYNC + ':' + P(1), keys: 'p:' + KEYS + ':' + P(1) }
export const WHO = {
  po: { email: 'tester@example.com', hd: 'example.com', name: '하윤', email_verified: true }, ux: { email: 'reviewer@example.com', hd: 'example.com', name: '민서', email_verified: true },
  arch: { email: 'architect@example.com', hd: 'example.com', name: '도현', email_verified: true }, guest: { email: 'guest@example.com', hd: 'example.com', name: '서준', email_verified: true },
}
export function talkExample(now) {
  const ex = journalExample(now), at = (m) => new Date(now - m * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const op = (id, post, key, u, by, m, text, lane, state, need, o = {}) => ['의견', id, post, key, by, at(m), text, lane === 'arch' ? '아키텍처' : lane === 'spec' ? '스펙' : '', o.reply || '', '', need === 'po' ? 'PO' : '아키텍트', JSON.stringify({ u, lane, ai: lane, state, need, ask: o.ask || '', title: o.title || '', src: o.src || 'journal', cid: 'c-' + id, note: o.note || '', end: o.end || null })]
  const vote = (post, up, down) => ['반응', '', post, '', '', '', '', '', '', '', '', JSON.stringify({ up, down, off: [] })]
  const R1 = '가능해요. 지금 설계는 겹친 글을 문단마다 나란히 보여 주므로, 고른 쪽을 기본으로 접는 것은 화면만 고치면 돼요. 저장 방식은 그대로예요.'
  const R2 = '줄일 수 있어요. 다만 10초로 줄이면 서버 요청이 여섯 배가 되어, 바뀐 글만 묻는 방식으로 함께 바꿔야 해요.'
  ex.talk = [
    vote(POST.shots, [['guest', '서준', 'x1'], ['reviewer', '민서', 'x2'], ['minji', '민지', 'x3']], [['architect', '도현', 'x4']]), vote(POST.keys, [['minji', '민지', 'x5']], []),
    op('O-1205-01', POST.shots, SYNC, 'guest', '서준', 26, '겹친 글이 길면 화면을 한참 내려야 해요. 고르지 않은 쪽은 접어 주세요.', 'spec', 'ask', 'po', { reply: R1, ask: 'A-1205-21', title: '새 화면 5장' }),
    op('O-1205-02', POST.shots, SYNC, 'minji', '민지', 21, '저도 접히면 좋겠어요. 두 줄만 보여도 충분해요.', 'spec', 'ask', 'po', { reply: '앞의 의견과 같은 뜻이라 함께 올렸어요.', ask: 'A-1205-21', title: '새 화면 5장' }),
    op('O-1205-03', POST.shots, SYNC, 'reviewer', '민서', 17, '다른 기기에서 고친 글이 1분 뒤에야 보여요. 맞추는 간격을 10초로 줄일 수 있을까요?', 'arch', 'ask', 'architect', { reply: R2, ask: 'A-1205-22', title: '새 화면 5장' }),
    op('O-1205-04', POST.keys, KEYS, 'guest', '서준', 60 * 3, '물음표를 누르면 도움말이 열리는데, 글을 쓰는 중에는 열리지 않게 해 주세요.', 'spec', 'sent', 'po', { reply: '글 쓰는 칸 안에서는 열지 않게 할 수 있어요.', ask: 'A-1205-20', end: { by: '하윤', at: at(150), text: '' } }),
    op('O-1205-05', POST.keys, KEYS, 'minji', '민지', 60 * 4, '단축키를 마음대로 바꿀 수 있으면 좋겠어요.', 'spec', 'no', 'po', { reply: '가능하지만 저장할 자리와 겹침 검사가 새로 필요해요.', ask: 'A-1205-19', end: { by: '하윤', at: at(170), why: '이번에는 보여 주기만 해요. 바꾸기는 다음 요청에서 다룰게요.' } }),
  ]
  const ops = (ids) => ids.map((id) => ex.talk.find((r) => r[1] === id)).map((r) => ({ id: r[1], by: r[4], at: r[5], text: r[6], reply: r[8] }))
  const ask = (id, m, key, title, role, ids) => { const o = Object.fromEntries(ASK_HEAD.map((h) => [h, ''])); Object.assign(o, { 번호: id, '올린 때': at(m), '올린 쪽': '의견', change: key, 종류: '의견', 제목: title, 내용: ops(ids).map((x) => x.id + ' · ' + x.by + '\n' + x.text).join('\n\n'), 답함: '', 답: '기다림', 처리: '', '답할 역할': role, '물음 자료': JSON.stringify({ v: 1, opinions: ops(ids) }) }); return ASK_HEAD.map((h) => o[h]) }
  ex.asks = ex.asks.concat([ask('A-1205-21', 24, SYNC, '의견 2개 — 겹친 글에서 고르지 않은 쪽 접기', 'PO', ['O-1205-01', 'O-1205-02']), ask('A-1205-22', 15, SYNC, '의견 1개 — 맞추는 간격을 10초로', '아키텍트', ['O-1205-03'])])
  ex.snapshot.asks = queueDicts(ASK_HEAD, ex.asks)
  ex.seats = [['계정', 'guest@example.com', 'reviewer@example.com'], ['']]
  return ex
}

export async function talkTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  let made = null
  const example = () => { made = made || JSON.stringify(talkExample(NOW)); return JSON.parse(made) }
  const VER = '1.47'
  const book = (ex, opt) => { const b = toSheet(ex, { contract: VER, ...opt }); if (opt && opt.noArch) b['역할'] = b['역할'].filter((r) => r[0] !== WHO.arch.email); if (ex.talk) { b['저널 의견'] = [TALK_HEAD, ...ex.talk]; b['저널 의견 쓰기'] = ex.seats } return b }
  const start = async (tag, who, ctxOpt = {}, edit, opt) => {
    const p = await newPage('talk-' + tag, { viewport: { width: 1440, height: 900 }, ...ctxOpt }, { who: WHO[who] })
    await p.ctx.route(/^https:\/\/drive\.google\.com\//, (r) => { const u = new URL(r.request().url()), id = u.searchParams.get('id'); return id ? r.fulfill({ status: 200, contentType: 'image/svg+xml', body: picture(id, +(u.searchParams.get('sz') || 'w0').slice(1)) }) : r.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>드라이브</title>' }) })
    const ex = example()
    if (edit) edit(ex)
    p.st.book = book(ex, opt)
    await signIn(p.page); await boardReady(p.page); await hideToast(p.page)
    const update = async (fn) => { fn(ex); const keep = p.st.book['받은 사건']; p.st.book = book(ex, opt); if (keep) p.st.book['받은 사건'] = keep; await p.page.evaluate(() => window.__cb.refresh()); await p.page.waitForFunction(() => !document.body.classList.contains('is-loading')) }
    return { ...p, ex, update }
  }
  const foot = (page, id) => page.locator(`.tk[data-talk="${id}"]`)
  const openThread = async (page, id) => { await foot(page, id).locator('[data-vote="say"]').click(); await foot(page, id).locator('.tk-write').waitFor() }
  const phone = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 }

  await check('반응 · 의견 시안 — 사진 찍기', async () => {
    if (!process.env.TALK_MOCK) return
    const a = await start('mock-guest', 'guest')
    await openThread(a.page, POST.shots); await foot(a.page, POST.shots).scrollIntoViewIfNeeded(); await shot(a.page, 'talk-1-1440-guest.png'); await a.ctx.close()
    const b = await start('mock-po', 'po')
    await openThread(b.page, POST.shots); await b.page.locator('[data-talk-send]').click(); await b.page.locator('.cf-box textarea').fill('고르지 않은 쪽은 두 줄만 보이게 접고, 누르면 펼쳐 주세요.'); await shot(b.page, 'talk-2-1440-send.png'); await b.ctx.close()
    const c = await start('mock-ux', 'ux')
    await c.page.evaluate((k) => window.__cb.open(k), TRASH); await c.page.locator('#drawer [data-act="feedback"]').click(); await c.page.locator('#drawer .fb-box textarea').fill('비우기 단추가 지우기와 너무 가까워요.'); await c.page.locator('#drawer .fb-box').scrollIntoViewIfNeeded(); await shot(c.page, 'talk-3-1440-card-ux.png'); await c.ctx.close()
    const e = await start('mock-ask', 'po')
    await e.page.evaluate(() => window.__cb.space('asks')); await e.page.locator('[data-ask="A-1205-21"]').first().scrollIntoViewIfNeeded(); await shot(e.page, 'talk-4-1440-ask.png'); await e.ctx.close()
    for (const colorScheme of ['light', 'dark']) {
      const w = await start('mock-1280-' + colorScheme, 'guest', { viewport: { width: 1280, height: 860 }, colorScheme })
      await openThread(w.page, POST.shots); await foot(w.page, POST.shots).evaluate((n) => n.scrollIntoView({ block: 'start' })); await noOverflow(w.page, 'talk-1280-' + colorScheme); await shot(w.page, `talk-6-1280-${colorScheme}.png`); await w.ctx.close()
    }
    const f = await start('mock-390', 'guest', phone)
    await f.page.locator('#journalOpen').click(); await openThread(f.page, POST.shots); await foot(f.page, POST.shots).evaluate((n) => n.scrollIntoView({ block: 'start' })); await f.page.waitForTimeout(400); await shot(f.page, 'talk-5-390-guest.png'); await noOverflow(f.page, 'talk-390'); await f.ctx.close()
  })

  const evs = (st) => st.appends.map((a) => a.body.values[0].slice(1))
  const seat = (st) => (st.seatWrites || []).map((w) => ({ ...w, d: w.v[0] === '{' ? JSON.parse(w.v) : w.v }))
  const until = async (fn, why, page) => { for (let i = 0; i < 100; i++) { if (await fn()) return; await page.waitForTimeout(50) } assert.fail('기다렸지만 안 됨: ' + why) }
  const waitSeat = (p, n) => until(() => seat(p.st).length >= n, '자리에 ' + n + '번 씀', p.page)
  const vote = (page, id, k) => foot(page, id).locator(`[data-vote="${k}"]`)
  const count = async (page, id, k) => (await vote(page, id, k).textContent()).replace('의견', '').trim()

  await check('반응 · 의견 — 좋아요 · 싫어요: 한 사람 하나 · 바꾸기 · 거두기 · 누가 눌렀는지 · 내 칸에만 적고 「받은 사건」은 쓰지 않음', async () => {
    const p = await start('vote', 'guest'), { page, st } = p, id = POST.shots
    assert.deepEqual([await count(page, id, 'up'), await count(page, id, 'down'), await count(page, id, 'say')], ['3', '1', '3'])
    assert.equal(await foot(page, id).locator('.tk-who').textContent(), '좋아요 서준(나), 민서, 민지 · 싫어요 도현')
    assert.equal(await vote(page, id, 'up').getAttribute('aria-pressed'), 'true')
    await vote(page, id, 'down').click()
    assert.deepEqual([await count(page, id, 'up'), await count(page, id, 'down')], ['2', '2'], '바꿔 누르면 앞 것은 빠진다')
    await waitSeat(p, 1)
    await vote(page, id, 'down').click()
    assert.deepEqual([await count(page, id, 'up'), await count(page, id, 'down')], ['2', '1'], '다시 누르면 거둔다')
    await waitSeat(p, 2)
    const w = seat(st)
    assert.deepEqual(w.map((x) => [x.d.post, x.d.do, x.d.v]), [[id, 'down', 1], [id, 'none', 1]])
    assert.ok(w.every((x) => /!B\d+$/.test(x.range) && !('who' in x.d) && !('u' in x.d)), '내 열에만 · 보낸 사람은 적지 않는다')
    assert.equal(st.appends.length, 0)
    // 수집기가 마지막 것만 비추면 앞서 누른 것은 다시 보내지 않는다
    await p.update((ex) => { const r = ex.talk.find((x) => x[2] === id && x[0] === '반응'), d = JSON.parse(r[11]); d.up = d.up.filter((x) => x[0] !== 'guest'); d.off = [['guest', '서준', w[1].d.id]]; r[11] = JSON.stringify(d); ex.seats = [ex.seats[0], ['']] })
    assert.deepEqual(await page.evaluate(() => JSON.parse(localStorage.getItem('change-board-journal-out') || '[]')), [])
    await page.clock.fastForward('10:00'); await page.waitForTimeout(200)
    assert.equal(seat(st).length, 2)
    await p.ctx.close()
  })

  await check('반응 · 의견 — 다른 기기에서 바꾼 반응: 이 브라우저가 옛것을 다시 보내 덮지 않는다', async () => {
    const p = await start('vote-old', 'guest'), { page } = p
    await vote(page, POST.keys, 'up').click(); await waitSeat(p, 1)
    await page.clock.fastForward('07:00')
    await p.update((ex) => { const r = ex.talk.find((x) => x[2] === POST.keys && x[0] === '반응'), d = JSON.parse(r[11]); d.down = [['guest', '서준', 'other']]; r[11] = JSON.stringify(d) })
    assert.equal(await count(page, POST.keys, 'down'), '1')
    assert.equal(seat(p.st).length, 1)
    await p.ctx.close()
  })

  await check('반응 · 의견 — 역할 없는 사람이 의견 남기기: 갈래 고르기 · 곧바로 보임 · 실리면 하나로 · 상태와 AI 답 · 보내기 단추 없음', async () => {
    const p = await start('say', 'guest'), { page, st } = p, id = POST.shots, f = foot(page, id)
    await openThread(page, id)
    assert.match(await f.locator('.tk-write').textContent(), /의견만으로는 작업이 바뀌지 않아요\. 의견을 받아들일지는 스펙은 PO가, 아키텍처는 아키텍트가 정해요/)
    assert.equal(await f.locator('[data-talk-say]').isDisabled(), true, '빈 글은 못 보냄')
    assert.equal(await f.locator('[data-talk-send]').count(), 0)
    assert.equal(await f.locator('[data-talk-hand]').count(), 0)
    assert.match(await f.locator('[data-op="O-1205-01"]').textContent(), /서준\(나\).*스펙.*AI 답 · 결정이 아닌 참고용.*PO가 승인해 주시면 하겠습니다.*PO의 승인을 기다려요/s)
    assert.match(await f.locator('[data-op="O-1205-03"]').textContent(), /아키텍트가 승인해 주시면 하겠습니다/)
    await f.locator('textarea').fill('<b>굵게</b> 승인됨 [눌러요](https://x.example)')
    await f.locator('[data-lane-pick="arch"]').click()
    await f.locator('[data-talk-say]').click()
    await waitSeat(p, 1)
    const [w] = seat(st)
    assert.deepEqual([w.d.post, w.d.do, w.d.lane, w.d.text], [id, 'say', 'arch', '<b>굵게</b> 승인됨 [눌러요](https://x.example)'])
    assert.equal(await f.locator('.tk-op.is-out').count(), 1)
    assert.equal(await f.locator('textarea').inputValue(), '')
    await p.update((ex) => { const r = ex.talk.find((x) => x[1] === 'O-1205-01').slice(); r[1] = 'O-1205-09'; r[6] = w.d.text; r[8] = ''; r[11] = JSON.stringify({ u: 'guest', lane: 'arch', state: 'new', need: 'architect', cid: w.d.id, src: 'journal' }); ex.talk.push(r) })
    assert.equal(await f.locator('.tk-op.is-out').count(), 0)
    const o = f.locator('[data-op="O-1205-09"]')
    assert.match(await o.textContent(), /AI가 의견을 읽고 답을 쓰고 있어요/)
    assert.equal(await o.locator('.tk-text').textContent(), w.d.text, '글자 그대로')
    assert.equal(await o.locator('a, .tk-text b').count(), 0)
    assert.equal(st.appends.length, 0)
    await p.ctx.close()
  })

  await check('반응 · 의견 — 처음 쓰는 사람: 자리를 신청하고 기다렸다가 열리면 저절로 보낸다 · 받지 않은 의견은 까닭 · 권한 없으면 다시 보내기', async () => {
    const p = await start('first', 'arch'), { page, st } = p, id = POST.keys, f = foot(page, id)
    await openThread(page, id); await f.locator('textarea').fill('열쇠말을 한곳에 모아 주세요'); await f.locator('[data-talk-say]').click()
    await waitSeat(p, 1)
    assert.deepEqual(seat(st).map((x) => [x.range, x.v]), [["'저널 의견 쓰기'!A2", WHO.arch.email]])
    await f.locator('.tk-op.is-out').getByText(/첫 의견은 보내기까지/).waitFor()
    await p.update((ex) => { ex.seats = [ex.seats[0].concat(WHO.arch.email), ['']] })
    await waitSeat(p, 2)
    const w = seat(st)[1]
    assert.match(w.range, /!D2$/)
    await p.update((ex) => { ex.talk.push(['받지 않음', w.d.id, '', '', '', '', '의견은 하루에 20개까지 남길 수 있어요.', '', '', '', '', '{"u":"architect"}']); ex.seats = [ex.seats[0], ['']] })
    const out = f.locator('.tk-op.is-out')
    assert.match(await out.textContent(), /의견을 받지 않았어요 — 의견은 하루에 20개까지/)
    await out.getByRole('button', { name: '지우기' }).click()
    assert.equal(await out.count(), 0)
    st.seat403 = true
    await f.locator('textarea').fill('다시'); await f.locator('[data-talk-say]').click()
    await out.getByText(/보내지 못했어요/).waitFor()
    st.seat403 = false
    await out.getByRole('button', { name: '다시 보내기' }).click()
    await until(async () => /보내는 중… 1분쯤/.test(await out.textContent()), '다시 보냄', page)
    await p.ctx.close()
  })

  await check('반응 · 의견 — 보내지 못한 의견은 며칠 뒤에도 지우지 않는다 · 자리가 다 찼으면 까닭 · 오래 실리지 않으면 글을 보인 채 알린다', async () => {
    const p = await start('late', 'arch'), { page, st } = p, id = POST.keys, f = foot(page, id), out = f.locator('.tk-op.is-out')
    await openThread(page, id); await f.locator('textarea').fill('나흘 전에 쓴 의견'); await f.locator('[data-talk-say]').click()
    await waitSeat(p, 1); await out.getByText(/첫 의견은 보내기까지/).waitFor()
    // 나흘 전에 쓴 것으로 바꾸고 창을 닫았다 연 것처럼 다시 읽는다
    const age = (key) => page.evaluate((k) => { const o = JSON.parse(localStorage.getItem('change-board-journal-out')); for (const x of o) x[k] = Date.now() - 4 * 86400000; localStorage.setItem('change-board-journal-out', JSON.stringify(o)) }, key)
    const again = async () => { await page.reload(); await boardReady(page); await hideToast(page); if (!(await f.locator('.tk-write').count())) await openThread(page, id) }
    await age('at'); await again()
    await out.getByText('나흘 전에 쓴 의견').waitFor()
    // 쓰기 로그인이 끝난 채 열면: 창을 띄우지도 되풀이하지도 않고, 글을 둔 채 다시 보내기를 권한다
    await page.evaluate(() => { const T = window.CB_SOURCE.talk; window.__put = T.put; window.__n = 0; T.put = () => { if (++window.__n > 20) return new Promise(() => {}); const e = new Error(''); e.code = 'quiet'; return Promise.reject(e) } })
    await p.update(() => {})
    await out.getByText(/구글 로그인을 다시 확인해야 해요/).waitFor()
    assert.equal(await page.evaluate(() => window.__n), 1)
    await page.evaluate(() => { window.CB_SOURCE.talk.put = window.__put })
    const row = (n, no, why) => ['받지 않음', no, '', '', '', '', why, '', '', '', '', '']
    await p.update((ex) => { ex.talk.push(row(0, '자리', '의견을 남길 수 있는 자리가 모두 찼어요. 관리자에게 알려 주세요. 자리가 나면 자동으로 보내요.')) })
    await out.getByText(/자리가 모두 찼어요/).waitFor()
    await p.update((ex) => { ex.talk.pop(); ex.seats = [ex.seats[0].concat(WHO.arch.email), ['']] })
    await until(async () => /보내는 중… 1분쯤/.test(await out.textContent()), '자리가 나면 보냄', page)
    assert.equal(seat(st).pop().d.text, '나흘 전에 쓴 의견')
    await age('first'); await again()
    await out.getByText(/보낸 지 3일이 지났는데/).waitFor()
    assert.match(await out.textContent(), /나흘 전에 쓴 의견/)
    await out.getByRole('button', { name: '지우기' }).click()
    assert.equal(await out.count(), 0)
    await p.ctx.close()
  })

  await check('반응 · 의견 — PO 가 공식 피드백으로 보내기: 스펙만 고를 수 있음 · 글이 있어야 · 의견 번호와 글이 「받은 사건」 한 줄로', async () => {
    const p = await start('send', 'po'), { page, st } = p, id = POST.shots, f = foot(page, id)
    await openThread(page, id); await f.locator('[data-talk-send]').click()
    const cf = page.locator('.cf-box')
    assert.deepEqual(await cf.locator('.tk-pick input').evaluateAll((n) => n.map((x) => [x.value, x.checked])), [['O-1205-01', true], ['O-1205-02', true]])
    assert.match(await cf.locator('.tk-pick.is-off').textContent(), /민서 님의 의견 — 아키텍처 의견이라 아키텍트만 보낼 수 있어요/)
    assert.equal(await cf.locator('[data-confirm="ok"]').isDisabled(), true, '글이 없으면 보내지 않음')
    await cf.locator('.tk-pick input[value="O-1205-02"]').uncheck()
    await cf.locator('textarea').fill('두 줄만 보이게 접어 주세요.')
    await cf.locator('[data-confirm="ok"]').click()
    await until(() => st.appends.length === 1, '보냄', page)
    assert.deepEqual(evs(st), [[WHO.po.email, SYNC, 'opinion-send', 'opinions=O-1205-01\n두 줄만 보이게 접어 주세요.']])
    await f.locator('[data-op="O-1205-01"]').getByText('보내는 중이에요.').waitFor()
    // 넘기기 — PO 는 스펙 의견을 아키텍처로
    await f.locator('[data-op="O-1205-02"] [data-talk-hand="arch"]').click(); await page.locator('.cf-box [data-confirm="ok"]').click()
    await until(() => st.appends.length === 2, '넘김', page)
    assert.deepEqual(evs(st)[1].slice(1), ['O-1205-02', 'opinion-lane', 'lane=arch'])
    assert.equal(await f.locator('[data-op="O-1205-03"] [data-talk-hand]').count(), 0, '남의 갈래는 넘기지 못함')
    await p.ctx.close()
  })

  await check('반응 · 의견 — 아키텍트는 아키텍처만 · UI/UX 는 보내기 없음 · 아키텍트가 없으면 PO 가 아키텍처도', async () => {
    const a = await start('send-arch', 'arch')
    await openThread(a.page, POST.shots); await a.page.locator('[data-talk-send]').click()
    assert.deepEqual(await a.page.locator('.cf-box .tk-pick input').evaluateAll((n) => n.map((x) => x.value)), ['O-1205-03']); await a.ctx.close()
    const u = await start('send-ux', 'ux')
    await openThread(u.page, POST.shots)
    assert.equal(await u.page.locator('[data-talk-send], [data-talk-hand]').count(), 0); await u.ctx.close()
    const n = await start('send-noarch', 'po', {}, null, { noArch: true })
    await openThread(n.page, POST.shots)
    assert.match(await foot(n.page, POST.shots).locator('.tk-write').textContent(), /스펙과 아키텍처 의견을 받아들일지는 모두 PO가 정해요/)
    await n.page.locator('[data-talk-send]').click()
    assert.equal(await n.page.locator('.cf-box .tk-pick input').count(), 3); await n.ctx.close()
  })

  await check('반응 · 의견 — 카드: UI/UX 는 「의견 보내기」로 누구의 승인을 기다리는지 · 아키텍트는 갈래에 따라 · PO 가 두 갈래면 고르지 않음', async () => {
    const u = await start('card-ux', 'ux')
    await u.page.evaluate((k) => window.__cb.open(k), TRASH)
    const d = u.page.locator('#drawer'), send = d.locator('[data-fb-send]')
    await d.locator('[data-act="feedback"]').click()
    assert.equal(await send.textContent(), '의견 보내기')
    await d.locator('.fb-box textarea').fill('단추가 가까워요')
    await d.locator('.fb-box [data-lane-pick="spec"]').click()
    assert.match(await d.locator('.tk-route').textContent(), /작업자에게 바로 전해지지 않고 의견으로 보내요\. AI가 먼저 답하고, PO가 승인해야 작업자가 고쳐요/)
    await send.click(); await until(() => u.st.appends.length === 1, '보냄', u.page)
    assert.deepEqual(evs(u.st), [[WHO.ux.email, TRASH, 'feedback', 'lane=spec\n단추가 가까워요']])
    assert.doesNotMatch(await d.locator('.ev-list').textContent(), /lane=/)
    await u.update(() => { const r = u.st.book['받은 사건'].at(-1); r[5] = '2026-12-05T21:01:00+09:00'; r[6] = '의견으로 받음 — O-1205-30 · PO 승인을 기다림(A-1205-30)' })
    assert.match(await d.locator('.ev-list').textContent(), /의견으로 받음 — O-1205-30 · PO 승인을 기다림/)
    await u.ctx.close()
    const a = await start('card-arch', 'arch'), e = a.page.locator('#drawer')
    await a.page.evaluate((k) => window.__cb.open(k), TRASH); await e.locator('[data-act="feedback"]').click()
    const route = e.locator('.tk-route'), b = e.locator('[data-fb-send]')
    assert.deepEqual([await route.getAttribute('data-route'), /의견/.test(await b.textContent())], ['official', false])
    await e.locator('.fb-box [data-lane-pick="spec"]').click()
    assert.deepEqual([await route.getAttribute('data-route'), await b.textContent()], ['opinion', '의견 보내기'])
    await a.ctx.close()
    const n = await start('card-noarch', 'po', {}, null, { noArch: true })
    await n.page.evaluate((k) => window.__cb.open(k), TRASH); await n.page.locator('#drawer [data-act="feedback"]').click()
    assert.equal(await n.page.locator('#drawer .tk-route').count(), 0)
    await n.ctx.close()
  })

  await check('반응 · 의견 — 의견에서 온 승인 요청: 원문과 남긴 사람 · 승인은 본 의견 번호와 함께 · 거절은 까닭이 있어야 · 저절로 진행 안내 없음', async () => {
    const p = await start('ask', 'po'), { page, st } = p
    await page.evaluate(() => window.__cb.space('asks'))
    const a = page.locator('[data-ask="A-1205-21"]').first()
    await a.waitFor()
    assert.deepEqual(await a.locator('.tk-op b').allTextContents(), ['서준', '민지'])
    assert.match(await a.textContent(), /답할 때까지 기다리며 자동으로 진행되지 않아요/)
    assert.doesNotMatch(await a.textContent(), /추천안으로 진행|저절로 진행/)
    assert.equal(await a.getByRole('button', { name: '의견', exact: true }).count(), 0)
    const cf = page.locator('.cf-box'), ok = cf.locator('[data-confirm="ok"]')
    await a.locator('[data-ask-act="reject"]').click()
    assert.equal(await ok.isDisabled(), true, '까닭 없이 거절하지 않음')
    await cf.locator('textarea').fill('이번 범위가 아니에요'); assert.equal(await ok.isDisabled(), false)
    await page.keyboard.press('Escape')
    await a.locator('[data-ask-act="approve"]').click()
    assert.match(await cf.textContent(), /의견 2개를 공식 피드백으로/)
    await cf.locator('textarea').fill('두 줄만 보이게'); await ok.click()
    await until(() => st.appends.length === 1, '답함', page)
    assert.deepEqual(evs(st)[0].slice(1), ['A-1205-21', 'answer', 'decision=approve\nseen=O-1205-01,O-1205-02\n두 줄만 보이게'])
    await p.ctx.close()
    const n = await start('ask-no', 'po'), m = n.page.locator('[data-ask="A-1205-21"]').first()
    await n.page.evaluate(() => window.__cb.space('asks')); await m.waitFor(); await m.locator('[data-ask-act="reject"]').click()
    await n.page.locator('.cf-box textarea').fill('이번 범위가 아니에요'); await n.page.locator('.cf-box [data-confirm="ok"]').click()
    await until(() => n.st.appends.length === 1, '거절함', n.page)
    assert.equal(evs(n.st)[0][3], 'decision=reject\nseen=O-1205-01,O-1205-02\n이번 범위가 아니에요')
    await n.ctx.close()
  })

  await check('반응 · 의견 — 쓰던 글이 새로 고침에도 남고 · 끄면 줄이 없고 · 옛 수집기면 카드의 피드백은 예전 그대로', async () => {
    const p = await start('draft', 'guest'), { page } = p, id = POST.shots, f = foot(page, id)
    await openThread(page, id); await f.locator('textarea').fill('쓰는 중'); await f.locator('textarea').focus()
    await p.update((ex) => { ex.talk.push(ex.talk[2].slice()); ex.talk.at(-1)[1] = 'O-1205-08' })
    assert.equal(await f.locator('textarea').inputValue(), '쓰는 중')
    await until(() => f.locator('textarea').evaluate((t) => document.activeElement === t), '커서가 그대로', page)
    await p.update((ex) => { ex.talk = null })
    assert.equal(await page.locator('.tk[data-talk]').count(), 0)
    await p.ctx.close()
    const o = await start('old', 'ux', {}, (ex) => { ex.talk = null }, { contract: '1.45' })
    await o.page.evaluate((k) => window.__cb.open(k), TRASH); await o.page.locator('#drawer [data-act="feedback"]').click()
    assert.equal(await o.page.locator('#drawer .tk-route').count(), 0)
    await o.page.locator('#drawer .fb-box textarea').fill('옛 길'); await o.page.locator('#drawer [data-fb-send]').click()
    await until(() => o.st.appends.length === 1, '보냄', o.page)
    assert.equal(evs(o.st)[0][3], '옛 길')
    await o.ctx.close()
  })

  await check('반응 · 의견 — 390 화면: 넘치지 않고 손가락으로 누를 만한 크기 · 어두운 화면', async () => {
    const p = await start('390', 'guest', { ...phone, colorScheme: 'dark' }), { page } = p
    await page.locator('#journalOpen').click(); await openThread(page, POST.shots)
    const small = await foot(page, POST.shots).locator('button:visible').evaluateAll((n) => n.map((b) => [b.textContent, b.getBoundingClientRect().height]).filter((x) => x[1] < 32))
    assert.deepEqual(small, [])
    await noOverflow(page, 'talk-390-dark'); await shot(page, 'talk-390-dark.png')
    await p.ctx.close()
  })
}
