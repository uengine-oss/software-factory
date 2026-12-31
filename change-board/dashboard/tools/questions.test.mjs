// (v1.31 · 2026-12-26 question-answer-in-asks) 작업자의 물음에 안을 골라 답하기 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='물음' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 카드 「답하기」 줄 → 자세히 맨 위에서 답(누르는 횟수) · 모두 추천안으로 한 번 · 하나만 다르게 · 글로 답하기 · 되돌리기 어려운 물음의 확인 ·
// 마감 글과 「기다려 주세요」 · 저절로 정한 것과 「바꾸기」 · 답 뒤 카드의 글 · 쓰던 글 지키기 · 역할 · 옛 시트 · 미리 보기 · 1280/390 밝게/어둡게.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { questionsExample, ASK_HEAD } from './example.mjs'

const SYNC = 'notes/offline-sync', LINK = 'notes/share-link-expiry', KEYS = 'notes/keyboard-shortcuts', TRASH = 'notes/add-trash-bin'
const Q = 'A-1205-11', HARD = 'A-1205-12', FREE = 'A-1205-13', AUTO = 'A-1205-10', CHANGED = 'A-1205-09'

export async function questionsTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp, buildScript } = h
  const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  const book = (ex, contract = '1.31') => toSheet(ex, { contract })
  const ansLine = (page, key) => page.locator(`.ans-slot[data-ans-key="${key}"] > .wt-line`)
  const inDrawer = (page, id) => page.locator(`#drawer .ask-box .q-card[data-ask="${id}"]`)
  const inTab = (page, id) => page.locator(`#asksView .q-card[data-ask="${id}"]`)
  const open = async (tag, opt, ex = questionsExample(NOW), contract) => {
    const x = await newPage('questions-' + tag, opt)
    x.st.book = book(ex, contract)
    await signIn(x.page)
    await boardReady(x.page)
    await hideToast(x.page)
    return { ...x, ex, sent: () => x.st.appends.map((a) => a.body.values[0].slice(2)) }
  }
  const until = async (fn, what) => { for (let i = 0; i < 100; i++) { if (await fn()) return; await new Promise((r) => setTimeout(r, 30)) } throw new Error('기다렸지만 안 됨: ' + what) }

  await check('(v1.31) 물음 — 휴대폰에서 카드 「답하기」 → 「모두 추천안으로」 두 번 누르면 끝 · 답 뒤 카드의 「물을 것」이 「답함」으로', async () => {
    const { ctx, page, st, ex, sent } = await open('two-taps', phone)
    const ln = ansLine(page, SYNC)
    assert.equal(await ln.textContent(), '답하기 · 21:32 에 추천안으로 — 정할 것 3개 · 오프라인에서 고친 글을 어떻게 합칠까요')
    assert.match(await page.locator(`.kc[data-key="${SYNC}"] [data-plan-ask]`).textContent(), /^물을 것 28분 전 오프라인에서/)
    await ln.click() // 1
    const card = inDrawer(page, Q)
    assert.equal(await page.locator('#drawer [data-panel="result"] > [data-part="ask"] > .ask-box').getAttribute('data-ask-which'), 'wait')
    const all = card.locator('[data-ask-act="recommend"]')
    assert.equal(await all.textContent(), '모두 추천안으로')
    await page.waitForTimeout(350)
    const b = await all.boundingBox()
    assert.ok(b.y + b.height < 844 && b.y > 0, '굴리지 않아도 보인다: ' + JSON.stringify(b))
    await all.click() // 2
    await card.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent(), [[Q, 'answer', 'decision=choose\npicks=1,1,1']])
    assert.match(await card.locator('[data-ask-pending]').textContent(), /보낸 답: 둘 다 남기고 표시만 · 노트 위에 한 줄 · 열 때 하나씩/)
    assert.equal(await ln.count(), 0, '보낸 뒤에는 「답하기」가 사라짐')
    // 수집기가 받은 뒤 — 카드가 「답함 — 이어서 진행해요」
    const r = ex.asks.find((x) => x[0] === Q), d = JSON.parse(r[18])
    delete d.due
    Object.assign(r, { 7: '예', 8: '고름', 9: kstIso(NOW + 30000), 10: 'PO · 하윤', 18: JSON.stringify({ ...d, picks: [1, 1, 1] }) })
    const evs = st.book['받은 사건']; st.book = book(ex); st.book['받은 사건'] = evs
    const last = evs[evs.length - 1]; last[5] = kstIso(NOW + 30000); last[6] = '고름 — 오프라인에서 고친 글을 어떻게 합칠까요'
    await page.clock.runFor(61000)
    const line = page.locator(`.kc[data-key="${SYNC}"] [data-plan-ask="${Q}"]`)
    await until(async () => (await line.getAttribute('data-plan')) === 'answered', '답함')
    assert.match(await line.textContent(), /^답함 .*둘 다 남기고 표시만 .*이어서 진행해요$/)
    assert.match(await page.locator(`#drawer .ask-box.done [data-ask="${Q}"] .q-ans`).textContent(), /답함 · PO · 하윤/)
    assert.equal(await page.locator('#drawer .ask-box.wait').isHidden(), true)
    await ctx.close()
  })

  await check('(v1.31) 물음 — 하나만 다른 안 · 덧붙일 말 · 글로 답하기는 글이 있어야 · 1분 읽기에도 고르던 것과 커서가 그대로', async () => {
    const { ctx, page, st, ex, sent } = await open('pick')
    await ansLine(page, SYNC).click()
    const card = inDrawer(page, Q), send = card.locator('[data-pick-send]')
    // (2026-12-26 녹화) 「발송 버튼이 없는데?」 — 추천안 단추 옆에 처음부터 있고, 안을 읽으며 내려가도 화면에 남는다
    const inView = async (x) => { const b = await x.boundingBox(); return !!b && b.y > 0 && b.y + b.height < page.viewportSize().height }
    assert.equal(await send.isEnabled(), true, '추천 그대로여도 보낼 수 있다')
    assert.equal(await card.locator('.pk-all > button').count(), 2, '두 단추가 나란히')
    assert.equal(await send.textContent(), '고른 대로 보내기')
    await card.locator('[data-pick="3:1"]').scrollIntoViewIfNeeded()
    await page.locator('#drawerBody').evaluate((n) => { n.scrollTop += 250 })
    assert.ok(await inView(send), '내려가도 보인다')
    await shot(page, 'questions-send-sticky-1280.png')
    assert.equal(await card.locator('input:checked').count(), 3)
    await card.locator('[data-pick="2:2"]').check()
    assert.equal(await send.textContent(), '고른 대로 보내기 · 추천과 다른 것 1')
    await card.locator('[data-pick="3:0"]').check()
    assert.equal(await send.isDisabled(), true)
    assert.match(await card.locator('[data-pick-need]').textContent(), /글로 답할게요/)
    const ta = card.locator('[data-pick-text]')
    await ta.pressSequentially('노트가 백 개 넘으면')
    // 다른 승인 요청이 새로 와도(시트가 바뀜) 쓰던 칸은 그대로
    ex.asks.unshift(['A-1205-14', kstIso(NOW), '작업자', SYNC, '결정', '새로 온 물음', '', '아니오', '기다림', '', '', '', '대기', '', '', 'PO', '', '', JSON.stringify({ v: 1, autoNo: 'none' })])
    st.book = book(ex)
    await page.clock.runFor(61000)
    await inDrawer(page, 'A-1205-14').waitFor()
    assert.equal(await page.evaluate(() => document.activeElement.getAttribute('data-pick-text')), '1', '커서가 그대로')
    await ta.pressSequentially(' 나눠서')
    assert.equal(await ta.inputValue(), '노트가 백 개 넘으면 나눠서')
    assert.equal(await card.locator('[data-pick="2:2"]').isChecked(), true)
    await shot(page, 'questions-pick-1280.png')
    await send.click()
    await card.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent(), [[Q, 'answer', 'decision=choose\npicks=1,2,0\n노트가 백 개 넘으면 나눠서']])
    const seen = await card.locator('[data-ask-pending]').boundingBox()
    assert.ok(seen.y > 0 && seen.y + seen.height < page.viewportSize().height, '보낸 답이 화면 안에: ' + JSON.stringify(seen))
    // 안 없이 온 물음은 글로
    await page.locator('#drawer .close').click()
    await ansLine(page, KEYS).click()
    const free = inDrawer(page, FREE)
    assert.equal(await free.locator('[data-ask-act="comment"]').isDisabled(), true)
    await free.locator('[data-pick-text]').fill('도움말 창 맨 위에 두세요')
    await free.locator('[data-ask-act="comment"]').click()
    await free.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent()[1], [FREE, 'answer', 'decision=comment\n도움말 창 맨 위에 두세요'])
    await ctx.close()
  })

  await check('(v1.31) 물음 — 되돌리기 어려운 일은 누르기 전에 무엇이 일어나는지 보이고 한 번 더 확인 · 옛 승인 요청의 승인도', async () => {
    const { ctx, page, st, sent } = await open('hard')
    await ansLine(page, LINK).click()
    const card = inDrawer(page, HARD)
    assert.match(await card.locator('[data-ask-effect]').textContent(), /^답하면 일어나는 일 — 운영 DB 의 shares 표에 .*\(실제 고객 자료\)$/)
    assert.equal(await card.locator('[data-auto]').getAttribute('data-auto'), 'hard')
    assert.equal(await card.locator('[data-ask-hold]').count(), 0)
    await shot(page, 'questions-hard-1280.png')
    await card.locator('[data-ask-act="recommend"]').click()
    const cf = page.locator('.cf-box')
    assert.match(await cf.locator('[data-warn]').textContent(), /몇 초 동안 공유 링크 저장이 멈춰요/)
    assert.match(await cf.textContent(), /→ 지금 더하기/)
    await page.locator('[data-confirm="cancel"]').click()
    assert.equal(st.appends.length, 0)
    await card.locator('[data-ask-act="recommend"]').click()
    await page.locator('[data-confirm="ok"]').click()
    await card.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent(), [[HARD, 'answer', 'decision=choose\npicks=1']])
    await page.locator('#drawer .close').click()
    await page.locator('#spTab-asks').click()
    const old = page.locator('#asksList .q-card[data-ask="A-1205-03"]') // 운영 SQL — 물음 자료 없음
    assert.equal(await old.locator('.pk-form, [data-auto]').count(), 0)
    await old.locator('[data-ask-act="approve"]').click()
    assert.match(await page.locator('[data-cf-effect]').textContent(), /승인하면 일어나는 일.*012_trash\.sql/)
    await page.locator('[data-confirm="ok"]').click()
    await old.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent()[1], ['A-1205-03', 'answer', 'decision=approve'])
    await ctx.close()
  })

  await check('(v1.31) 물음 — 「21:32 에 추천안으로 진행해요」 · 「기다려 주세요」는 답이 아니라 시계만 멈춤 · 마감이 지나면 글이 바뀜 · 설계 문서의 절 읽기', async () => {
    const { ctx, page, st, ex, sent } = await open('due')
    await ansLine(page, SYNC).click()
    const card = inDrawer(page, Q)
    assert.match(await card.locator('[data-auto="due"]').textContent(), /^21:32 에 추천안으로 진행해요 — 그 전에 답하면/)
    await card.locator('[data-ask-doc] > summary').click()
    assert.match(await card.locator('[data-ask-doc]').textContent(), /문서 읽기 — design\.md 「충돌」.*문단마다 번호를 붙여/s)
    await card.locator('[data-ask-doc-open="design"]').click()
    await page.locator('#drawer .docs .tab[data-doc="design"][aria-selected="true"]').waitFor()
    await card.locator('[data-ask-hold]').click()
    await card.locator('[data-auto="holding"]').waitFor()
    assert.deepEqual(sent(), [[Q, 'answer', 'decision=wait']])
    assert.equal(await card.locator('[data-ask-act="recommend"]').isEnabled(), true, '멈추는 동안에도 답할 수 있다')
    assert.equal(await card.getAttribute('data-state'), 'wait')
    const r = ex.asks.find((x) => x[0] === Q), d = JSON.parse(r[18]), due = d.due
    r[18] = JSON.stringify({ ...d, due: undefined, autoNo: 'held', wait: { at: kstIso(NOW + 30000), by: 'PO · 하윤' } })
    const evs = st.book['받은 사건']; st.book = book(ex); st.book['받은 사건'] = evs
    const last = evs[evs.length - 1]; last[5] = kstIso(NOW + 30000); last[6] = '기다림'
    await page.clock.runFor(61000)
    await card.locator('[data-auto="held"]').waitFor()
    assert.match(await card.locator('[data-auto="held"]').textContent(), /답할 때까지 기다려요 — .*하윤 · 21:00/)
    assert.doesNotMatch(await ansLine(page, SYNC).textContent(), /추천안으로/)
    r[18] = JSON.stringify({ ...d, due: undefined, autoNo: 'held', wait: { at: kstIso(NOW + 30000), by: '', lost: true } })
    st.book = book(ex); st.book['받은 사건'] = evs
    await page.clock.runFor(61000)
    await card.locator('[data-auto="lost"]').waitFor()
    assert.match(await card.locator('[data-auto="lost"]').textContent(), /다시 답해 주세요/)
    // 마감이 지났는데 수집기가 아직이면
    r[18] = JSON.stringify({ ...d, due }); st.book = book(ex); st.book['받은 사건'] = evs
    await page.clock.runFor(33 * 60000)
    await card.locator('[data-auto="late"]').waitFor()
    assert.match(await card.locator('[data-auto="late"]').textContent(), /지금 답하면 그 답이 먼저예요/)
    await ctx.close()
  })

  await check('(v1.31) 물음 — 승인 요청 칸의 「자동으로 정한 것」: 언제 · 어떤 안들 가운데 · 까닭 · 기다린 시간 · 바꾸기 → decision=change · 자세히에도', async () => {
    const { ctx, page, st, ex, sent } = await open('history')
    await page.locator('#spTab-asks').click()
    assert.equal(await page.locator('#asksAutoN').textContent(), '2')
    assert.equal(await page.locator('#asksAuto').getAttribute('open'), '', '하루 안의 것이 있으면 펼쳐 있음')
    assert.equal(await page.locator(`#asksDoneList [data-ask="${AUTO}"]`).count(), 0, '사람이 답한 것과 섞지 않는다')
    const c = inTab(page, AUTO)
    assert.match(await c.textContent(), /자동 · 추천안.*추천안으로 정함 · 12-05 19:30 · 까닭: 1시간 동안 답이 없었어요.*30일.*7일.*긴 출장에도/)
    assert.equal(await c.locator('[data-live]').textContent(), '✓ 30일')
    assert.match(await inTab(page, CHANGED).textContent(), /자동 → 바꿈.*✓ 날짜와 시각.*바꿈 · PO · 하윤 .*날짜로 보여 주세요/)
    await c.scrollIntoViewIfNeeded()
    await shot(page, 'questions-history-1280.png')
    await c.locator('[data-ask-change-open]').click()
    const send = c.locator('[data-pick-send="change"]')
    assert.equal(await send.isDisabled(), true, '같은 안이면 보낼 것이 없다')
    await c.locator('[data-pick="1:2"]').check()
    await shot(page, 'questions-change-1280.png')
    await send.click()
    await c.locator('[data-ask-pending]').waitFor()
    assert.deepEqual(sent(), [[AUTO, 'answer', 'decision=change\npicks=2']])
    // 수집기가 받은 뒤 — 고르는 칸은 닫히고 바꾼 것이 이력에
    const r = ex.asks.find((x) => x[0] === AUTO), evs = st.book['받은 사건']
    r[18] = JSON.stringify({ ...JSON.parse(r[18]), changed: [{ at: kstIso(NOW + 30000), by: 'PO · 하윤', picks: [2], text: '' }] })
    st.book = toSheet(ex, { contract: '1.31' }); st.book['받은 사건'] = evs
    evs[evs.length - 1][5] = kstIso(NOW + 30000); evs[evs.length - 1][6] = '바꿈'
    await page.clock.runFor(61000)
    await c.locator('.pk-changed').waitFor()
    assert.equal(await c.locator('.pk-form').count(), 0, '보낸 뒤 고르는 칸은 닫힌다')
    assert.equal(await c.locator('[data-live]').textContent(), '✓ 7일')
    await c.locator('[data-ask-change]').first().click()
    assert.match(await inDrawer(page, AUTO).textContent(), /자동 → 바꿈/)
    await ctx.close()
    const y = await open('history-trash')
    await y.page.locator(`.kc[data-key="${TRASH}"]`).click()
    assert.match(await inDrawer(y.page, CHANGED).textContent(), /자동 → 바꿈/)
    await y.ctx.close()
  })

  await check('(v1.31) 물음 — 답할 역할이 아니면 안을 읽기만 · 「물음 자료」 칸이 없는 옛 시트와 꼴이 틀린 자료는 예전 그대로', async () => {
    const ex = questionsExample(NOW)
    ex.roles = [['tester@example.com', '하윤', false, true, false]]
    const { ctx, page } = await open('role', {}, ex)
    await ansLine(page, SYNC).click()
    const card = inDrawer(page, Q)
    assert.equal(await card.locator('input, [data-ask-act], [data-ask-hold]').count(), 0)
    assert.equal(await card.locator('.pk-read .pk-name').count(), 7)
    assert.equal(await card.locator('[data-ask-why]').getAttribute('data-ask-why'), 'role')
    await ctx.close()
    const y = await open('old', {}, questionsExample(NOW), '1.30')
    y.st.book['승인 요청'] = y.st.book['승인 요청'].map((r) => r.slice(0, 16))
    await y.page.reload()
    await boardReady(y.page)
    assert.equal(await y.page.locator('.ans-slot > *').count(), 0)
    await y.page.locator('#spTab-asks').click()
    assert.equal(await inTab(y.page, Q).locator('[data-ask-act]').count(), 3, '승인 · 거절 · 의견')
    assert.equal(await y.page.locator('#asksAuto').isHidden(), true)
    y.st.book = book(questionsExample(NOW))
    y.st.book['승인 요청'].forEach((r) => { if (r[0] === Q) r[18] = '{"choices":[{"q":"x","options":[{}]}]}' })
    await y.page.reload() // (칸은 주소에 남아 승인 요청 칸으로 다시 열린다)
    await inTab(y.page, Q).waitFor()
    assert.equal(await inTab(y.page, Q).locator('[data-ask-act]').count(), 3)
    await y.ctx.close()
  })

  await check('(v1.31) 물음 — 1280 · 390 밝게 · 어둡게 · 목록 보기 · 스냅숏 미리 보기', async () => {
    for (const [tag, opt] of [['1280-light', {}], ['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page } = await open(tag, opt)
      const ln = ansLine(page, SYNC)
      await ln.evaluate((n) => n.scrollIntoView({ block: 'center', inline: 'center' }))
      await shot(page, `questions-board-${tag}.png`)
      await noOverflow(page, 'questions-' + tag)
      await ln.click()
      await page.waitForTimeout(400)
      await shot(page, `questions-answer-${tag}.png`)
      await noOverflow(page, 'questions-answer-' + tag)
      await page.locator('#drawer .close').click()
      await page.locator('[data-view="list"]').first().click()
      const lv = page.locator(`.lv-card[data-key="${SYNC}"] > .ans-slot > .wt-line`)
      await lv.evaluate((n) => n.scrollIntoView({ block: 'center' }))
      await shot(page, `questions-list-${tag}.png`)
      await page.locator('#spTab-asks').click()
      await shot(page, `questions-tab-${tag}.png`, true)
      await noOverflow(page, 'questions-tab-' + tag)
      await ctx.close()
    }
    const ex = questionsExample(NOW), snapFile = path.join(tmp, 'snapshot-questions.json'), PV = path.join(tmp, 'preview-questions')
    assert.equal(Object.keys(ex.snapshot.asks[0]).length, ASK_HEAD.length)
    fs.writeFileSync(snapFile, JSON.stringify(ex.snapshot))
    execFileSync('node', [buildScript, PV, '--preview', snapFile], { stdio: 'pipe' })
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, locale: 'ko-KR' })
    const page = await ctx.newPage()
    page.on('pageerror', (e) => problems.push(`[preview-questions] pageerror: ${e.message}`))
    await page.clock.install({ time: NOW })
    await page.goto('file://' + path.join(PV, 'index.html'))
    await page.locator('.kb-col').first().waitFor()
    await ansLine(page, SYNC).click()
    assert.equal(await inDrawer(page, Q).locator('.pk-read .pk-name').count(), 7)
    assert.equal(await inDrawer(page, Q).locator('input, [data-ask-hold]').count(), 0, '미리 보기에서는 보내지 않음')
    await ctx.close()
  })
}
