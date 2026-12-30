// (v1.40) 새 요청 카드 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='요청 카드' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'

export async function requestCardTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, example, toSheet, kstIso, NOW } = h
  const book = (contract = '1.40') => {
    const b = toSheet(example(NOW))
    b['정보'].find((r) => r[0] === '약속 판')[1] = contract
    return b
  }
  const rowOf = (b, has) => b['받은 사건'].findIndex((r) => r[3] === 'propose' && String(r[4]).includes(has)) + 1 // 시트의 행 번호
  const BOOK = '장애가 났을 때', card = (page, id) => page.locator(`.kc[data-rq-id="${id}"]`)
  const flow = (page, id) => page.evaluate((k) => { const n = document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`); return n ? n.getAttribute('data-flow') : '' }, id)

  await check('요청 카드 — 자세히(글 · 첨부 · 보낸 사람) · change 단추 없음 · 버리기 확인 창 → 받은 사건 한 줄 · 버리는 중 테두리 · 「버림」 열 · 다시 안 나타남', async () => {
    const b = book(), row = rowOf(b, BOOK), id = 'row:' + row, at = b['받은 사건'][row - 1][0]
    const { ctx, page, st } = await newPage('request-drop', {}, { book: b })
    await signIn(page)
    await boardReady(page)
    await shot(page, 'request-cards-1280-light.png')
    await card(page, id).click()
    const d = page.locator('#drawer')
    await d.locator('.rq-detail').waitFor()
    assert.match(await d.locator('.rq-full').textContent(), /새벽에 연락받은 사람이/)
    assert.match(await d.textContent(), /도현[\s\S]*지난 장애 기록\.pdf[\s\S]*연락망/)
    assert.equal(await d.locator('[data-act], .acts, .fb-box').count(), 0, 'Accept · 피드백 · 승인 · 보류 · 질문하기는 없다')
    await shot(page, 'request-detail-1280-light.png')
    // 취소하면 아무것도 보내지 않는다
    await d.locator('[data-rq-drop]').click()
    await page.locator('.cf-box').waitFor()
    await shot(page, 'request-drop-confirm-1280-light.png')
    await page.keyboard.press('Escape')
    assert.equal(st.appends.length, 0)
    await d.locator('[data-rq-drop]').click()
    await page.locator('.cf-box textarea, .cf-box input').first().fill('이미 있는 문서예요')
    let go
    const held = new Promise((r) => { go = r })
    await ctx.route(/:append/, async (r) => { await held; await r.fallback() })
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction((k) => { const n = document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`); return n && n.getAttribute('data-flow') === 'send' }, id)
    assert.ok(await d.locator('[data-rq-drop]').isDisabled())
    go()
    await page.waitForFunction((k) => { const n = document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`); return n && n.getAttribute('data-flow') === 'wait' }, id)
    assert.deepEqual(st.appends[0].body.values[0].slice(2), [id, 'request-drop', 'at=' + at + '\n이미 있는 문서예요'])
    assert.ok(await d.locator('[data-rq-drop]').isDisabled(), '처리될 때까지 두 번 누를 수 없다')
    await shot(page, 'request-dropping-detail-1280-light.png')
    await d.locator('.close').click()
    await shot(page, 'request-dropping-1280-light.png')
    // 수집기: 요청 줄 · 버리기 줄에 결과
    const ev = st.book['받은 사건'], drop = ev.at(-1)
    drop[5] = kstIso(NOW + 30000); drop[6] = '요청 버림'
    ev[row - 1][6] = '요청 버림 — 2026-12-05 21:01 · 시험 사용자 · 이미 있는 문서예요'
    await page.clock.fastForward(61000)
    await page.locator(`.kb-col[data-stage="버림"] .rq-card[data-rq-id="${id}"]`).waitFor()
    assert.equal(await page.locator(`.kb-col[data-stage="접수"] .rq-card[data-rq-id="${id}"]`).count(), 0)
    assert.equal(await flow(page, id), '')
    await card(page, id).click()
    assert.match(await d.locator('[data-rq-result]').textContent(), /시험 사용자 · 이미 있는 문서예요/)
    assert.equal(await d.locator('[data-rq-drop]').count(), 0)
    await shot(page, 'request-dropped-1280-light.png')
    await ctx.close()
  })

  await check('요청 카드 — 버리기가 거절되면 까닭을 보이고 카드는 그대로 · 버린 지 30일이 넘으면 「버림」 열에서도 빠짐 · 하루 넘은 만들어진 요청은 없음', async () => {
    const b = book(), row = rowOf(b, BOOK), id = 'row:' + row
    b['받은 사건'].push([kstIso(NOW - 20000), 'tester@example.com', id, 'request-drop', 'at=x', kstIso(NOW - 5000), '실패: 모르는 요청'])
    const old = (n, result) => [kstIso(NOW - n * 864e5), 'tester@example.com', 'book', 'propose', 'review=none\n\n오래된 요청 ' + n, kstIso(NOW - n * 864e5), result]
    b['받은 사건'].splice(1, 0, old(40, '요청 버림 — 2026-10-26 21:00 · 하윤'), old(20, '요청 버림 — 2026-11-15 21:00 · 하윤'), old(3, 'change 만듦 — book/none-here'))
    b['받은 사건'].at(-1)[2] = 'row:' + (row + 3)
    const { ctx, page } = await newPage('request-drop-bad', {}, { book: b })
    await signIn(page)
    await boardReady(page)
    assert.deepEqual(await page.$$eval('.rq-card .kc-title', (n) => n.map((x) => x.textContent).filter((t) => t.startsWith('오래된'))), ['오래된 요청 20'])
    await card(page, 'row:' + (row + 3)).click()
    assert.match(await page.locator('#drawer .act-msg.bad').textContent(), /모르는 요청/)
    assert.ok(!(await page.locator('#drawer [data-rq-drop]').isDisabled()))
    // 목록 — 「접수」 칩 개수 · 펼침
    await page.locator('#drawer .close').click()
    await page.locator('[data-view="list"]').first().click()
    const chip = page.locator('#lvChips [data-stage="접수"]')
    const n = Number(await chip.locator('b').textContent())
    await chip.click()
    assert.equal(await page.locator('#lvList .lv-card').count(), n)
    assert.equal(await page.locator('#lvList .lv-card[data-rq]').count(), 4)
    await page.locator('#lvList .lv-card[data-rq="received"] .lv-toggle').first().click()
    await page.locator('#lvList .rq-detail').waitFor()
    await shot(page, 'request-list-1280-light.png')
    await ctx.close()
  })

  await check('요청 카드 — PO 가 아니면 버리기 닫힘과 까닭 · 옛 수집기(약속 1.39)면 단추 없음', async () => {
    for (const [name, contract] of [['request-old', '1.39'], ['request-role', '1.40']]) {
      const b = book(contract), id = 'row:' + rowOf(b, BOOK)
      if (name === 'request-role') { const me = b['역할'].find((r) => r[0] === 'tester@example.com'); assert.ok(me); me[2] = false }
      const { ctx, page } = await newPage(name, {}, { book: b })
      await signIn(page)
      await boardReady(page)
      await card(page, id).click()
      const btn = page.locator('#drawer [data-rq-drop]')
      if (name === 'request-old') assert.equal(await btn.count(), 0)
      else { assert.ok(await btn.isDisabled()); assert.match(await page.locator('#drawer [data-why="request-drop"]').textContent(), /PO/) }
      await ctx.close()
    }
  })

  for (const scheme of ['light', 'dark']) {
    await check('요청 카드 — 휴대폰 390 ' + scheme + ' 에서 카드 · 자세히 · 확인 창이 넘치지 않음', async () => {
      const b = book(), id = 'row:' + rowOf(b, BOOK)
      const { ctx, page } = await newPage('request-phone-' + scheme, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme }, { book: b })
      await signIn(page)
      await boardReady(page)
      if (await page.locator('#lvList .lv-card').count()) await page.locator('[data-view="board"]').first().tap()
      await card(page, id).scrollIntoViewIfNeeded()
      await noOverflow(page, 'request-' + scheme)
      await shot(page, `request-cards-390-${scheme}.png`)
      await card(page, id).tap()
      await page.locator('#drawer .rq-detail').waitFor()
      await noOverflow(page, 'request-detail-' + scheme)
      await shot(page, `request-detail-390-${scheme}.png`)
      await page.locator('#drawer [data-rq-drop]').tap()
      await page.locator('.cf-box').waitFor()
      await shot(page, `request-drop-confirm-390-${scheme}.png`)
      await page.locator('.cf-box [data-confirm="ok"]').tap()
      await page.waitForFunction((k) => { const n = document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`); return n && n.getAttribute('data-flow') === 'wait' }, id)
      await page.locator('#drawer .close').tap()
      await shot(page, `request-dropping-390-${scheme}.png`)
      await ctx.close()
    })
  }
}
