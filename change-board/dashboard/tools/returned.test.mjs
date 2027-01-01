// 검수 대기에서 피드백을 받으면 「구현 중」으로 — 카드 · 목록 · 자세히의 까닭 한 줄과 Accept 가 닫히고 다시 열리는 때. test.mjs 가 끝에서 부른다.
//   ONLY='피드백 받아' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'
import { questionsExample } from './example.mjs'

export async function returnedTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW } = h
  const GUIDE = 'book/onboarding-guide', SYNC = 'notes/offline-sync'
  const STAGE = 4, HELD = 21, ACT = 22 // 단계 · 보류 · 사건 진행 열
  const AT = NOW - 25 * 60e3
  const back = (r, at = AT) => { r[STAGE] = '구현 중'; r[ACT] = 'feedback: 피드백 받아 고치는 중 · ' + kstIso(at) } // 수집기 sheet.py 가 쓰는 꼴
  const rowOf = (b, k) => b['변경'].find((r) => r[0] === k)
  const book = (edit) => { const b = toSheet(questionsExample(NOW), { contract: '1.44' }); if (edit) edit(b); return b }
  const open = async (name, opt, b) => {
    const r = await newPage('returned-' + name, opt, { book: b })
    await signIn(r.page); await boardReady(r.page)
    if (await r.page.locator('#lvList .lv-card').count()) await r.page.locator('[data-view="board"]').first().tap()
    return r
  }
  const card = (page, k) => page.locator(`.kc[data-key="${k}"]`)
  const inCol = (page, stage, k) => page.locator(`.kb-col[data-stage="${stage}"] .kc[data-key="${k}"]`)
  const line = (page, k) => card(page, k).locator('.fb-back')

  await check('피드백 받아 고치는 중 — 검수 대기 카드가 구현 중 열로 · 까닭 한 줄과 때 · Accept 없음 · 다시 검수를 요청하면 줄이 사라지고 Accept 가 돌아옴', async () => {
    const { ctx, page, st } = await open('board', {}, book())
    const r = rowOf(st.book, GUIDE), was = [r[STAGE], r[ACT]]
    assert.equal(was[0], '검수 대기')
    assert.equal(await inCol(page, '검수 대기', GUIDE).count(), 1)
    assert.equal(await page.locator('.fb-back').count(), 0, '처음에는 아무 카드에도 없다')
    await hideToast(page)
    await card(page, GUIDE).scrollIntoViewIfNeeded()
    await shot(page, 'returned-before-1280-light.png')
    back(r)
    await page.clock.fastForward(61000)
    await inCol(page, '구현 중', GUIDE).waitFor()
    assert.match(await line(page, GUIDE).textContent(), /^피드백 받아 고치는 중 2\d분 전$/)
    assert.match(await line(page, GUIDE).getAttribute('title'), /^피드백을 받아 구현 중으로 돌아왔어요 — 작업자가 고친 뒤 다시 검수를 요청하면 검수 대기로 돌아와요 · 피드백 /)
    assert.equal(await line(page, SYNC).count(), 0, '처음 만드는 중인 카드에는 없다')
    assert.equal(await card(page, GUIDE).locator('.pill.ev').filter({ hasText: '고치는 중' }).count(), 0, '사건 알약으로 두 번 보이지 않는다')
    assert.equal(await page.locator(`.kc-rv[data-rv-row="${GUIDE}"] [data-rv-act="accept"]`).count(), 0)
    await hideToast(page)
    await card(page, GUIDE).scrollIntoViewIfNeeded()
    await shot(page, 'returned-board-1280-light.png')
    await card(page, GUIDE).click()
    const d = page.locator('#drawer')
    assert.match(await d.locator('.d-back').textContent(), /^피드백 받아 고치는 중/)
    assert.equal(await d.locator('.d-stage-desc').textContent(), '피드백을 받아 구현 중으로 돌아왔어요 — 작업자가 고친 뒤 다시 검수를 요청하면 검수 대기로 돌아와요')
    assert.match(await d.locator('.acts').textContent(), /피드백을 받아 고치는 중이에요\(.+ 피드백\) — 작업자가 고친 뒤 다시 검수를 요청하면 Accept 를 누를 수 있어요/)
    assert.equal(await d.locator('.acts [data-act="accept"]:not([disabled])').count(), 0)
    await page.waitForTimeout(300)
    await shot(page, 'returned-detail-1280-light.png')
    await page.keyboard.press('Escape')
    ;[r[STAGE], r[ACT]] = was
    await page.clock.fastForward(61000)
    await inCol(page, '검수 대기', GUIDE).waitFor()
    assert.equal(await line(page, GUIDE).count(), 0)
    assert.equal(await page.locator(`.kc-rv[data-rv-row="${GUIDE}"] [data-rv-act="accept"]`).count(), 1)
    await ctx.close()
  })

  await check('피드백 받아 고치는 중 — 보류한 채면 판단 보류 열의 「피드백 받은 뒤 멈춤」 · 때를 못 읽는 칸은 줄 없이 구현 중 · 목록 보기에도 같은 줄', async () => {
    const { ctx, page, st } = await open('held', {}, book((b) => { const r = rowOf(b, GUIDE); back(r); r[HELD] = kstIso(NOW - 20 * 60e3) }))
    assert.equal(await inCol(page, '판단 보류', GUIDE).count(), 1)
    assert.match(await line(page, GUIDE).textContent(), /^피드백 받은 뒤 멈춤/)
    const r = rowOf(st.book, GUIDE)
    r[HELD] = ''
    await page.clock.fastForward(61000)
    await inCol(page, '구현 중', GUIDE).waitFor()
    await page.locator('[data-view="list"]').first().click()
    const lv = page.locator(`#lvList .lv-card[data-key="${GUIDE}"] .fb-back, #lvList [data-key="${GUIDE}"] .fb-back`).first()
    assert.match(await lv.textContent(), /^피드백 받아 고치는 중/)
    await hideToast(page)
    await lv.scrollIntoViewIfNeeded()
    await shot(page, 'returned-list-1280-light.png')
    await page.locator('[data-view="board"]').first().click()
    r[ACT] = 'feedback: 피드백 받아 고치는 중 · 모름'
    await page.clock.fastForward(61000)
    await page.waitForFunction((k) => !document.querySelector(`.kc[data-key="${k}"] .fb-back`), GUIDE)
    assert.equal(await inCol(page, '구현 중', GUIDE).count(), 1)
    await ctx.close()
  })

  for (const scheme of ['light', 'dark']) {
    await check('피드백 받아 고치는 중 — 휴대폰 390 ' + scheme + ': 넘치지 않음 · 카드 · 자세히', async () => {
      const { ctx, page } = await open('phone-' + scheme, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme }, book((b) => back(rowOf(b, GUIDE))))
      await hideToast(page)
      await line(page, GUIDE).evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
      const b = await line(page, GUIDE).boundingBox()
      assert.ok(b.x >= 0 && b.x + b.width <= 390, JSON.stringify(b))
      await noOverflow(page, 'returned-' + scheme)
      await shot(page, `returned-390-${scheme}.png`)
      await card(page, GUIDE).tap()
      await page.locator('#drawer .d-back').waitFor()
      await page.waitForTimeout(300)
      await noOverflow(page, 'returned-detail-' + scheme)
      await shot(page, `returned-detail-390-${scheme}.png`)
      await ctx.close()
    })
  }
}
