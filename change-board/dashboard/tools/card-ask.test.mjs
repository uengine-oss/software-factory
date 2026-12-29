// (v1.25 · 2026-12-20 change-card-questions) change 카드의 「질문하기」 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='질문하기' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 자세히 「검수 · 피드백」 칸의 「질문하기」(피드백과 따로) · 글 필수 · 보낸 줄은 qa-ask(피드백 아님) · 처리 중 · 답 기다림 ·
// 답이 오면 그 카드 · 「질문 · 단순 작업」 칸 양쪽(change 링크) · 질문이 피드백 · 보류로 안 가는 것 · 끝난 change · 읽기 전용 · 약속 1.23 시트는 단추 없음 ·
// 휴대폰 390(밝게 · 어둡게) · 1280(밝게 · 어둡게).
import assert from 'node:assert/strict'

export async function cardAskTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW } = h
  const KEY = 'notes/export-pdf' // 구현 중
  const ENDED = 'notes/dark-theme-tokens' // 종료
  const book = () => toSheet(example(NOW), { contract: '1.25' })
  const open = async (page, key) => {
    await page.locator(`.kc[data-key="${key}"]`).click()
    await page.locator('#drawer .detail').waitFor()
    await page.locator('#drawer .cq-box').waitFor()
  }
  const qaRow = (id, key, status, text, answer = '', answeredAt = '') => [id, kstIso(NOW + 30000), '대시보드', '질문', text, '', status, answer ? '예' : '아니오', answer, answeredAt,
    'change ' + key, '', '', key, '']
  const evRows = (st) => st.book['받은 사건'].filter((r) => r[2] === KEY)

  await check('(v1.25) 질문하기 — 카드 「검수 · 피드백」 칸에 피드백과 따로 · 글 필수 · qa-ask 줄 · 처리 중 · 답 기다림 → 답이 카드 · 질문 칸 양쪽에 · 피드백 · 보류로 안 감', async () => {
    const { ctx, page, st } = await newPage('card-ask', {}, { book: book() })
    await signIn(page)
    await boardReady(page)
    await open(page, KEY)
    const box = page.locator('#drawer .cq-box')
    assert.equal(await box.locator('[data-cq-ask]').count(), 1)
    assert.equal(await page.locator('#drawer .acts [data-act="feedback"]').count(), 1, '피드백 단추는 그대로')
    assert.match(await box.locator('.cq-lead').textContent(), /작업 지시가 아니라서 재작업 · 보류가 되지 않고/)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.scrollHeight })
    await shot(page, 'card-ask-detail-1280-light.png')
    // 확인 창: 글이 비면 보내기 닫힘
    await box.locator('[data-cq-ask]').click()
    const cf = page.locator('.cf-box')
    await cf.waitFor()
    assert.equal(await cf.locator('h4').textContent(), '질문하기 — ' + KEY)
    assert.match(await cf.textContent(), /질문은 작업 지시가 아니에요 — 고치게 하려면 「피드백 보내기」를 쓰세요/)
    assert.equal(await cf.locator('[data-confirm="ok"]').isDisabled(), true)
    await cf.locator('textarea').fill('뭐하고있니??')
    assert.equal(await cf.locator('[data-confirm="ok"]').isDisabled(), false)
    await shot(page, 'card-ask-confirm-1280-light.png')
    await cf.locator('[data-confirm="ok"]').click()
    await cf.waitFor({ state: 'detached' })
    await box.locator('[data-cq-pending]').waitFor()
    // 보낸 줄: qa-ask 한 줄뿐 — feedback · hold 줄은 없다
    assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(1)), [['tester@example.com', KEY, 'qa-ask', '뭐하고있니??']])
    assert.equal(await box.locator('[data-cq-ask]').isDisabled(), true, '처리 중에는 또 보내지 않음')
    assert.match(await page.locator('#drawer .acts .act-msg').first().textContent(), /^「질문하기」 보냈어요/)
    // 수집기: 받음 → 질문 칸에 Q- 번호(change 칸) · 답 기다림
    const evs = st.book['받은 사건']; const r = evs[evs.length - 1]
    r[5] = kstIso(NOW + 20000); r[6] = '질문 접수 — Q-1220-01 · 오케스트레이터가 답함(작업 지시 아님)'
    st.book['질문'].splice(1, 0, qaRow('Q-1220-01', KEY, '접수', '뭐하고있니??'))
    await page.clock.fastForward(61000)
    const card = box.locator('.q-card.qa[data-qa="Q-1220-01"]')
    await card.waitFor()
    assert.equal(await card.getAttribute('data-state'), 'wait')
    assert.equal(await card.locator('[data-qa-status]').textContent(), '접수')
    assert.equal(await box.locator('[data-cq-pending]').count(), 0)
    assert.equal(await box.locator('[data-cq-ask]').isDisabled(), false)
    assert.equal(await card.locator('[data-asked]').count(), 0, '이 카드 안에서는 change 링크를 또 보이지 않음')
    await shot(page, 'card-ask-waiting-1280-light.png')
    // 전체 「질문 · 단순 작업」 칸에도 — change 링크와 함께
    await page.keyboard.press('Escape')
    await page.locator('#spTab-qa').click()
    const qcard = page.locator('#qaList .q-card.qa[data-qa="Q-1220-01"]')
    await qcard.waitFor()
    assert.equal(await qcard.locator('.q-text').textContent(), '뭐하고있니??')
    assert.match(await qcard.locator('.q-change').textContent(), /^질문한 change/)
    assert.equal(await qcard.locator('[data-moved]').textContent(), KEY)
    // 오케스트레이터가 답함 → 두 곳 모두 답이 보이고 종에 새 답
    const q = st.book['질문'].find((x) => x[0] === 'Q-1220-01')
    q[6] = '답함'; q[7] = '예'; q[8] = '**시험을 돌리는 중**이에요. 끝나면 검수 요청을 보내요.'; q[9] = kstIso(NOW + 90000)
    await page.clock.fastForward(61000)
    await page.waitForFunction(() => document.querySelector('#qaList .q-card.qa[data-qa="Q-1220-01"] [data-qa-status]')?.textContent === '답함')
    assert.match(await qcard.locator('details[data-qa-ans] .md').textContent(), /시험을 돌리는 중이에요/)
    await page.locator('#spTab-changes').click()
    await open(page, KEY)
    const card2 = page.locator('#drawer .cq-box .q-card.qa[data-qa="Q-1220-01"]')
    await card2.waitFor()
    assert.equal(await card2.locator('[data-qa-status]').textContent(), '답함')
    assert.equal(await card2.locator('details[data-qa-ans]').evaluate((d) => d.open), true, '새 답은 펼쳐서')
    assert.match(await card2.locator('details[data-qa-ans] .md').textContent(), /시험을 돌리는 중이에요/)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.scrollHeight })
    await shot(page, 'card-ask-answered-1280-light.png')
    assert.equal(st.appends.length, 1, '질문은 피드백 · 보류를 더하지 않음')
    assert.equal(evRows(st).filter((r) => r[3] !== 'qa-ask').length, 0)
    await noOverflow(page, 'card-ask-1280')
    await ctx.close()
  })

  await check('(v1.25) 질문하기 — 끝난 change · 받지 않은 질문 까닭 · 역할 없음(보기만) · 약속 1.23 시트는 칸 없음', async () => {
    {
      const { ctx, page, st } = await newPage('card-ask-ended', {}, { book: book() })
      await signIn(page)
      await boardReady(page)
      await open(page, ENDED)
      const box = page.locator('#drawer .cq-box')
      await box.locator('[data-cq-ask]').click()
      await page.locator('.cf-box textarea').fill('왜 이렇게 만들었나요')
      await page.locator('.cf-box [data-confirm="ok"]').click()
      await box.locator('[data-cq-pending]').waitFor()
      assert.deepEqual(st.appends[0].body.values[0].slice(2), [ENDED, 'qa-ask', '왜 이렇게 만들었나요'])
      const evs = st.book['받은 사건']; const r = evs[evs.length - 1]
      r[5] = kstIso(NOW + 20000); r[6] = '실패: 모르는 change'
      await page.clock.fastForward(61000)
      await box.locator('[data-cq-bad]').waitFor()
      assert.match(await box.locator('[data-cq-bad]').textContent(), /질문을 받지 않았어요 — 실패: 모르는 change/)
      await ctx.close()
    }
    {
      const { ctx, page } = await newPage('card-ask-viewer', {}, { book: book(), canWrite: false })
      await signIn(page)
      await boardReady(page)
      await open(page, KEY)
      assert.equal(await page.locator('#drawer .cq-box [data-cq-ask]').count() + await page.locator('#drawer .cq-box [data-cq-why]').count(), 1)
      await ctx.close()
    }
    {
      const { ctx, page } = await newPage('card-ask-123', {}, { book: toSheet(example(NOW), { contract: '1.23' }) })
      await signIn(page)
      await boardReady(page)
      await page.locator(`.kc[data-key="${KEY}"]`).click()
      await page.locator('#drawer .detail').waitFor()
      assert.equal(await page.locator('#drawer .cq-box:not([hidden]) [data-cq-ask]').count(), 0, '옛 수집기는 qa-ask 를 모름')
      await ctx.close()
    }
  })

  await check('(v1.25) 질문하기 — 휴대폰 390 · 1280 어둡게(질문 · 답 · 질문 칸)', async () => {
    for (const [scheme, vp, tag] of [['light', { width: 390, height: 844 }, '390-light'], ['dark', { width: 390, height: 844 }, '390-dark'], ['dark', { width: 1280, height: 860 }, '1280-dark']]) {
      const b = book()
      b['질문'].splice(1, 0, qaRow('Q-1220-02', KEY, '답함', '남은 일이 뭐예요?', '- 시험 한 개\n- 영상 두 편', kstIso(NOW + 60000)), qaRow('Q-1220-03', KEY, '접수', '언제 끝나요?'))
      const mobile = vp.width < 500
      const { ctx, page } = await newPage('card-ask-' + tag, { viewport: vp, colorScheme: scheme, ...(mobile ? { isMobile: true, hasTouch: true } : {}) }, { book: b })
      await signIn(page, 'https://www.example.com/factory/?open=' + encodeURIComponent(KEY))
      await page.locator('#drawer .cq-box .q-card.qa').first().waitFor()
      await hideToast(page)
      const box = page.locator('#drawer .cq-box')
      assert.deepEqual(await box.locator('.q-card.qa').evaluateAll((n) => n.map((x) => x.dataset.qa)), ['Q-1220-03', 'Q-1220-02'], '답 기다림 먼저')
      await box.scrollIntoViewIfNeeded()
      await page.locator('#drawerBody').evaluate((n) => { n.scrollTop = n.scrollHeight })
      await noOverflow(page, 'card-ask-' + tag)
      await shot(page, `card-ask-${tag}.png`)
      await ctx.close()
    }
  })

  await check('(v1.25) 질문하기 — 칸반 카드 배지: 답 기다림 → 답 옴(읽기 전까지) → 자세히를 열면 사라짐 · 휴대폰 390 · 1280 밝게 · 어둡게', async () => {
    const badge = (page, st) => page.locator(`.kb-li:has(.kc[data-key="${KEY}"]) [data-qk-bell="${st}"]`)
    for (const [scheme, vp, tag] of [['light', { width: 1280, height: 860 }, '1280-light'], ['dark', { width: 1280, height: 860 }, '1280-dark'], ['light', { width: 390, height: 844 }, '390-light'], ['dark', { width: 390, height: 844 }, '390-dark']]) {
      const b = book()
      b['질문'].splice(1, 0, qaRow('Q-1220-04', KEY, '접수', '언제 끝나요?'))
      const mobile = vp.width < 500
      const { ctx, page, st } = await newPage('card-ask-badge-' + tag, { viewport: vp, colorScheme: scheme, ...(mobile ? { isMobile: true, hasTouch: true } : {}) }, { book: b })
      await signIn(page)
      await boardReady(page)
      await hideToast(page)
      await badge(page, 'wait').waitFor()
      assert.equal(await badge(page, 'wait').textContent(), '❓ 답 기다림')
      assert.equal(await badge(page, 'new').count(), 0)
      assert.equal(await page.locator('.ask-slot [data-qk-bell]').count(), 1, '질문이 걸린 카드만')
      await page.locator(`.kc[data-key="${KEY}"]`).scrollIntoViewIfNeeded()
      await noOverflow(page, 'card-ask-badge-' + tag)
      await shot(page, `card-ask-badge-wait-${tag}.png`)
      // 답이 옴 → 「💬 답 옴」
      const q = st.book['질문'].find((x) => x[0] === 'Q-1220-04')
      q[6] = '답함'; q[7] = '예'; q[8] = '시험만 남았어요.'; q[9] = kstIso(NOW + 90000)
      await page.clock.fastForward(61000)
      await badge(page, 'new').waitFor()
      assert.equal(await badge(page, 'new').textContent(), '💬 답 옴')
      assert.equal(await badge(page, 'wait').count(), 0)
      await page.locator(`.kc[data-key="${KEY}"]`).scrollIntoViewIfNeeded()
      await shot(page, `card-ask-badge-answered-${tag}.png`)
      // 배지를 누르면 자세히 → 읽은 것이라 배지가 사라진다
      await badge(page, 'new').click()
      await page.locator('#drawer .cq-box .q-card.qa').waitFor()
      await page.keyboard.press('Escape')
      await page.waitForFunction(() => !document.querySelector('.ask-slot [data-qk-bell]'))
      await ctx.close()
    }
  })

  // (2026-12-20 데모 녹화에서 찾음) 자세히에서 묻고 서랍을 닫은 채 보드에 있을 때 답이 오면 「💬 답 옴」이 떠야 한다 —
  // 닫힌 서랍(hidden)에 남은 .cq-box 가 20초 읽기마다 답을 「읽은 것」으로 치면 배지 · 질문 칸 「새 답」이 사라졌다.
  await check('(v1.25) 질문하기 — 자세히를 닫고 보드에 있는 동안 답이 오면 칸반 「💬 답 옴」(닫힌 서랍은 읽은 것으로 치지 않음)', async () => {
    const b = book()
    b['질문'].splice(1, 0, qaRow('Q-1220-05', KEY, '접수', '뭐하고있니??'))
    const { ctx, page, st } = await newPage('card-ask-closed', {}, { book: b })
    await signIn(page)
    await boardReady(page)
    await hideToast(page)
    await open(page, KEY)
    await page.locator('#drawer .cq-box .q-card.qa[data-qa="Q-1220-05"]').waitFor()
    await page.keyboard.press('Escape')
    const badge = (s) => page.locator(`.kb-li:has(.kc[data-key="${KEY}"]) [data-qk-bell="${s}"]`)
    await badge('wait').waitFor()
    const q = st.book['질문'].find((x) => x[0] === 'Q-1220-05')
    q[6] = '답함'; q[7] = '예'; q[8] = '시험만 남았어요.'; q[9] = kstIso(NOW + 90000)
    await page.clock.fastForward(61000)
    await badge('new').waitFor({ timeout: 8000 })
    assert.equal(await badge('wait').count(), 0)
    // 질문 칸에서도 아직 안 읽은 「새 답」 — 그 칸을 보면 읽은 것으로(보드의 배지도 사라진다)
    await page.locator('#spTab-qa').click()
    await page.locator('#qaList .q-card.qa[data-qa="Q-1220-05"] [data-new]').waitFor()
    await page.locator('#spTab-changes').click()
    await page.waitForFunction(() => !document.querySelector('.ask-slot [data-qk-bell]'))
    await ctx.close()
  })
}
