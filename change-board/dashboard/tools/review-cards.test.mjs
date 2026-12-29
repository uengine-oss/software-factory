// (v1.41) 검수 대기 카드의 Accept · 반려 · 「판단 보류」 열 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='검수 카드' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'

export async function reviewCardTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW } = h
  const KEY = 'notes/add-trash-bin', PR_HEAD = 'head=a1b2c3d4e5f60718293a4b5c6d7e8f9012345678', FIX = '되살린 노트가 원래 폴더로 돌아가지 않아요.\n폴더가 없으면 「받은 노트」로 보내 주세요.'
  const HELD = 21 // 「변경」 탭의 보류 칸
  const book = ({ contract = '1.41', held = [], edit } = {}) => {
    const b = toSheet(example(NOW))
    b['정보'].find((r) => r[0] === '약속 판')[1] = contract
    held.forEach((k) => { b['변경'].find((r) => r[0] === k)[HELD] = kstIso(NOW - 3 * 3600e3) })
    if (edit) edit(b)
    return b
  }
  const only = (b, po, uiux) => { const me = b['역할'].find((r) => r[0] === 'tester@example.com'); me[2] = po; me[3] = uiux; me[4] = false }
  const card = (page, k = KEY) => page.locator(`.kc[data-key="${k}"]`)
  const row = (page, k = KEY) => page.locator(`.kc-rv[data-rv-row="${k}"]`)
  const btn = (page, kind, k = KEY) => row(page, k).locator(`[data-rv-act="${kind}"]`)
  const inCol = (page, stage, k = KEY) => page.locator(`.kb-col[data-stage="${stage}"] .kc[data-key="${k}"]`)
  const count = (page, stage) => page.locator(`.kb-col[data-stage="${stage}"] .kb-count`).textContent()
  const kpi = (page) => page.locator('.kpi[data-kpi="review"] .kpi-value').evaluate((n) => n.firstChild.textContent)
  const flow = (page, want, k = KEY) => page.waitForFunction(([key, w]) => { const n = document.querySelector(`.kb-li[data-flow-key="${key}"] > .flow`); return (n ? n.getAttribute('data-flow') : '') === w }, [k, want])
  const drawerShut = (page) => page.locator('#drawer .drawer').evaluateAll((n) => n.every((x) => !x.offsetParent && !x.getClientRects().length))
  const openAt = async (o, book_, name) => { const r = await newPage(name, o, { book: book_ }); await signIn(r.page); await boardReady(r.page); return r }

  await check('검수 카드 — 카드에서 바로 Accept: 자세히 안 열림 · 확인 창(취소하면 보내지 않음) · head= 줄 · 처리 중 테두리', async () => {
    const { ctx, page, st } = await openAt({}, book(), 'rv-accept')
    assert.deepEqual(await page.$$eval('.kb-col .kc-rv:not([hidden])', (n) => [...new Set(n.map((x) => x.closest('.kb-col').dataset.stage))]), ['구현 중', '검수 대기'])
    assert.equal(await page.locator('.kb-col[data-stage="검수 대기"] .kc-rv').count(), 2)
    assert.equal(await row(page).locator('.kc-mk-lead').textContent(), '검수를 마쳤나요?')
    assert.deepEqual(await row(page).locator('button').allTextContents(), ['Accept', '반려', '…'])
    await row(page).scrollIntoViewIfNeeded()
    await hideToast(page)
    await shot(page, 'review-cards-1280-light.png')
    await btn(page, 'accept').click()
    const cf = page.locator('.cf-box')
    await cf.waitFor()
    assert.ok(await drawerShut(page), '자세히 보기가 열리지 않는다')
    assert.match(await cf.textContent(), /PR #41 의 지금 커밋 a1b2c3d/)
    assert.doesNotMatch(await cf.textContent(), /보류/)
    await page.keyboard.press('Escape')
    await cf.waitFor({ state: 'detached' })
    assert.equal(st.appends.length, 0, '확인하지 않으면 보내지 않는다')
    await btn(page, 'accept').click()
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await flow(page, 'wait')
    assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(1)), [['tester@example.com', KEY, 'accept', PR_HEAD]])
    assert.ok(await row(page).isHidden(), '처리하는 동안은 단추 줄을 거둔다')
    assert.ok(await drawerShut(page))
    await ctx.close()
  })

  await check('검수 카드 — 반려: 글이 없으면 못 보냄 · feedback 줄(reject · 버림 아님) · 취소하면 쓰던 글이 자세히에도 남음 · 보내지 못하면 카드에 까닭, 글은 그대로', async () => {
    const { ctx, page, st } = await openAt({}, book(), 'rv-reject')
    await btn(page, 'feedback').click()
    const cf = page.locator('.cf-box'), ok = cf.locator('[data-confirm="ok"]'), ta = cf.locator('textarea')
    await cf.waitFor()
    assert.ok(await drawerShut(page))
    assert.equal(await cf.locator('h4').textContent(), '반려 — 다시 작업')
    assert.ok(await ok.isDisabled())
    assert.equal(await cf.locator('.cf-need').textContent(), '무엇을 고칠지 적어야 보낼 수 있어요.')
    await ta.fill('   \n ')
    assert.ok(await ok.isDisabled(), '빈칸만으로는 못 보낸다')
    await shot(page, 'review-reject-empty-1280-light.png')
    await ta.fill(FIX)
    assert.ok(await ok.isEnabled())
    await cf.locator('[data-confirm="cancel"]').click()
    assert.equal(st.appends.length, 0)
    // 자세히: 단추 이름도 「반려」, 쓰던 글은 한 벌
    await card(page).click()
    const acts = page.locator('#drawer .acts')
    assert.equal(await acts.locator('[data-act="feedback"] b').textContent(), '반려')
    await acts.locator('[data-act="feedback"]').click()
    assert.equal(await acts.locator('.fb-box textarea').inputValue(), FIX)
    assert.equal(await acts.locator('[data-fb-send]').textContent(), '반려 보내기')
    await shot(page, 'review-detail-1280-light.png')
    await page.locator('#drawer .close').click()
    // 보내지 못함 → 까닭이 카드에, 다시 열면 글 그대로
    let broken = true
    await ctx.route(/:append/, (r) => (broken ? r.fulfill({ status: 400, contentType: 'application/json', body: '{"error":{"code":400,"message":"시험용 고장"}}' }) : r.fallback()))
    await btn(page, 'feedback').click()
    assert.equal(await ta.inputValue(), FIX)
    await ok.click()
    await row(page).locator('[data-rv-lead="bad"]').waitFor()
    broken = false
    await btn(page, 'feedback').click()
    assert.equal(await ta.inputValue(), FIX)
    await ok.click()
    await flow(page, 'wait')
    assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(2)), [[KEY, 'feedback', FIX]])
    assert.ok(await row(page).isHidden())
    // 다음에 열면 빈 글에서 시작 · 다른 단계의 이름은 그대로 「피드백 보내기」
    await card(page, 'notes/offline-sync').click()
    assert.equal(await acts.locator('[data-act="feedback"] b').textContent(), '피드백 보내기')
    await ctx.close()
  })

  await check('검수 카드 — 자세히의 「보류」 → 곧바로 「판단 보류」 열 · 검수 대기 수에서 빠짐 · 목록 칩 · 「보류 풀기」로 돌아옴 · 다른 단계의 보류는 제 열', async () => {
    const { ctx, page, st } = await openAt({}, book(), 'rv-hold')
    assert.equal(await kpi(page), '2')
    await card(page).click()
    const acts = page.locator('#drawer .acts')
    assert.match(await acts.locator('[data-act="hold"]').textContent(), /보류판단 보류로 옮겨 둠/)
    await acts.locator('[data-act="hold"]').click()
    await inCol(page, '판단 보류').waitFor()
    assert.equal(st.appends[0].body.values[0][3], 'hold')
    assert.deepEqual([await count(page, '검수 대기'), await count(page, '판단 보류'), await kpi(page)], ['1', '1', '1'])
    assert.match(await page.locator('.kpi[data-kpi="review"] .kpi-sub').textContent(), /판단 보류 1 따로$/)
    assert.match(await page.locator('#drawer .d-stage').textContent(), /판단 보류/)
    assert.match(await acts.locator('[data-act="unhold"]').textContent(), /검수 대기로 되돌림/)
    assert.ok(await acts.locator('[data-act="accept"]').isEnabled(), '판단 보류에서도 바로 Accept')
    // 수집기가 처리한 뒤에도 그대로
    const ev = st.book['받은 사건'].at(-1); ev[5] = kstIso(NOW + 30000); ev[6] = '보류함'
    st.book['변경'].find((r) => r[0] === KEY)[HELD] = kstIso(NOW + 30000)
    await page.clock.fastForward(61000)
    await flow(page, '')
    assert.equal(await inCol(page, '판단 보류').count(), 1)
    await shot(page, 'review-held-detail-1280-light.png')
    await page.locator('#drawer .close').click()
    await row(page).scrollIntoViewIfNeeded()
    await hideToast(page)
    await shot(page, 'review-held-1280-light.png')
    // 목록: 칩 · 거르기
    await page.locator('[data-view="list"]').first().click()
    const chip = page.locator('#lvChips [data-stage="판단 보류"]')
    assert.equal(await chip.locator('b').textContent(), '1')
    assert.equal(await page.locator('#lvChips [data-stage="검수 대기"] b').textContent(), '1')
    await chip.click()
    assert.deepEqual(await page.$$eval('#lvList .lv-card', (n) => n.map((x) => x.dataset.key)), [KEY])
    await shot(page, 'review-held-list-1280-light.png')
    await chip.click()
    await page.locator('[data-view="board"]').first().click()
    // 보류 풀기
    await card(page).click()
    await acts.locator('[data-act="unhold"]').click()
    await inCol(page, '검수 대기').waitFor()
    assert.equal(await kpi(page), '2')
    await page.locator('#drawer .close').click()
    // 앞 단계에 걸린 보류는 제 열에
    assert.equal(await inCol(page, 'proposal 검토', 'notes/print-margins').locator('[data-held]').textContent(), '보류')
    await ctx.close()
  })

  await check('검수 카드 — 「…」: 보류 · 버림을 카드에서 바로 · 자세히 안 열림 · 바깥 누르기 · Esc · 버림은 확인 창 · 판단 보류에서는 보류 풀기', async () => {
    const { ctx, page, st } = await openAt({}, book(), 'rv-more')
    const more = (k = KEY) => row(page, k).locator('[data-rv-more]'), menu = page.locator('.rv-menu')
    await row(page).scrollIntoViewIfNeeded()
    await hideToast(page)
    await more().click()
    assert.deepEqual(await menu.locator('b').allTextContents(), ['보류', '버림'])
    assert.ok(await drawerShut(page))
    assert.equal(await more().getAttribute('aria-expanded'), 'true')
    await shot(page, 'review-more-1280-light.png')
    await page.keyboard.press('ArrowDown')
    assert.equal(await page.evaluate(() => document.activeElement.dataset.rvAct), 'drop')
    await page.keyboard.press('Escape')
    assert.equal(await menu.count(), 0)
    assert.equal(await page.evaluate(() => document.activeElement.dataset.rvMore), KEY)
    await more().click(); await more().click()
    assert.equal(await menu.count(), 0, '한 번 더 누르면 닫힌다')
    await more().click(); await page.mouse.click(4, 4)
    assert.equal(await menu.count(), 0)
    assert.equal(st.appends.length, 0)
    // 버림: 확인 창 — 취소하면 보내지 않음
    await more().click(); await menu.locator('[data-rv-act="drop"]').click()
    const cf = page.locator('.cf-box')
    await cf.waitFor()
    assert.equal(await menu.count(), 0)
    assert.match(await cf.locator('h4').textContent(), /^버림/)
    await cf.locator('[data-confirm="cancel"]').click()
    assert.equal(st.appends.length, 0)
    // 보류: 곧바로 판단 보류 열로 → 거기서는 보류 풀기
    await more().click(); await menu.locator('[data-rv-act="hold"]').click()
    await inCol(page, '판단 보류').waitFor()
    assert.ok(await drawerShut(page))
    await more().click()
    assert.deepEqual(await menu.locator('b').allTextContents(), ['보류 풀기', '버림'])
    await menu.locator('[data-rv-act="unhold"]').click()
    await inCol(page, '검수 대기').waitFor()
    await more().click(); await menu.locator('[data-rv-act="drop"]').click()
    await cf.locator('textarea').fill('필요 없어짐')
    await cf.locator('[data-confirm="ok"]').click()
    await flow(page, 'wait')
    assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(2)), [[KEY, 'hold', ''], [KEY, 'unhold', ''], [KEY, 'drop', '필요 없어짐']])
    assert.ok(await row(page).isHidden())
    await ctx.close()
  })

  await check('검수 카드 — 판단 보류 카드에서 바로 Accept(보류가 먼저 풀린다고 알림) · 반려(보류도 풀림)', async () => {
    for (const kind of ['accept', 'feedback']) {
      const { ctx, page, st } = await openAt({}, book({ held: [KEY] }), 'rv-held-' + kind)
      await inCol(page, '판단 보류').waitFor()
      assert.match(await row(page).locator('.kc-mk-lead').textContent(), /^판단을 미뤄 뒀어요 · 3시간 전$/)
      await btn(page, kind).click()
      const cf = page.locator('.cf-box')
      await cf.waitFor()
      assert.match(await cf.textContent(), kind === 'accept' ? /보류가 먼저 풀려요\./ : /보류도 함께 풀려요\./)
      if (kind === 'feedback') await cf.locator('textarea').fill(FIX)
      await shot(page, `review-held-${kind}-1280-light.png`)
      await cf.locator('[data-confirm="ok"]').click()
      await flow(page, 'wait')
      assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(2)), [[KEY, kind, kind === 'accept' ? PR_HEAD : FIX]], '보류 풀기를 따로 보내지 않는다')
      await ctx.close()
    }
  })

  await check('검수 카드 — 닫힌 경우: 옛 수집기(약속 1.40)는 보류 중 Accept 를 닫고 까닭 · PO 가 아니면 반려만 · 역할 없음 · 쓸 수 없는 사람은 줄 없음', async () => {
    {
      const { ctx, page } = await openAt({}, book({ contract: '1.40', held: [KEY] }), 'rv-old')
      await inCol(page, '판단 보류').waitFor()
      assert.ok(await btn(page, 'accept').isDisabled())
      assert.equal(await row(page).locator('[data-rv-lead="why"]').textContent(), 'Accept 할 수 없어요 — 보류 중이에요 — 먼저 보류를 풀어 주세요')
      await row(page).scrollIntoViewIfNeeded()
      await hideToast(page)
      await shot(page, 'review-old-collector-1280-light.png')
      await btn(page, 'feedback').click()
      assert.match(await page.locator('.cf-box').textContent(), /보류는 그대로 남아요\./)
      await ctx.close()
    }
    {
      const { ctx, page } = await openAt({}, book({ edit: (b) => only(b, false, true) }), 'rv-uiux')
      assert.deepEqual(await row(page).locator('button').allTextContents(), ['반려'])
      await ctx.close()
    }
    {
      const { ctx, page } = await openAt({}, book({ edit: (b) => only(b, false, false) }), 'rv-norole')
      assert.equal(await page.locator('.kc-rv:not([hidden])').count(), 0)
      await ctx.close()
    }
    {
      const { ctx, page } = await newPage('rv-viewer', {}, { book: book(), canWrite: false })
      await signIn(page)
      await boardReady(page)
      await page.waitForFunction(() => [...document.querySelectorAll('.kc-rv')].every((n) => n.hidden))
      await ctx.close()
    }
  })

  await check('검수 카드 — 세로 보기에서도 줄이 카드에 붙음', async () => {
    const { ctx, page } = await openAt({}, book({ held: ['book/onboarding-guide'] }), 'rv-rows')
    await page.locator('#layoutSeg [data-layout="rows"]').click()
    for (const k of [KEY, 'book/onboarding-guide']) {
      const [a, b] = await page.evaluate((key) => { const c = document.querySelector(`.kc[data-key="${key}"]`).getBoundingClientRect(), r = document.querySelector(`.kc-rv[data-rv-row="${key}"]`).getBoundingClientRect(); return [c.bottom, r.top] }, k)
      assert.ok(b <= a + 0.5 && b > a - 14, `카드 끝 ${a} · 줄 ${b}`)
    }
    await row(page).scrollIntoViewIfNeeded()
    await hideToast(page)
    await shot(page, 'review-rows-1280-light.png')
    await ctx.close()
  })

  for (const scheme of ['light', 'dark']) {
    await check('검수 카드 — ' + scheme + ' 휴대폰 390 · PC 1280: 단추 높이 44px · 넘치지 않음 · 누르면 확인 창만', async () => {
      const b = () => book({ held: ['book/onboarding-guide'] })
      const { ctx, page } = await openAt({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme }, b(), 'rv-phone-' + scheme)
      if (await page.locator('#lvList .lv-card').count()) await page.locator('[data-view="board"]').first().tap()
      await hideToast(page)
      for (const [k, n] of [[KEY, 'review'], ['book/onboarding-guide', 'held']]) {
        await row(page, k).evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
        for (const kind of ['accept', 'feedback']) {
          const box = await btn(page, kind, k).boundingBox()
          assert.ok(box.height >= 44 && box.x >= 0 && box.x + box.width <= 390, JSON.stringify(box))
        }
        await noOverflow(page, `rv-${n}-${scheme}`)
        await shot(page, `review-${n}-390-${scheme}.png`)
      }
      await row(page).locator('[data-rv-more]').tap()
      for (const x of await page.locator('.rv-item').all()) { const b = await x.boundingBox(); assert.ok(b.height >= 44 && b.x >= 0 && b.x + b.width <= 390, JSON.stringify(b)) }
      await shot(page, `review-more-390-${scheme}.png`)
      await page.keyboard.press('Escape')
      await btn(page, 'feedback').tap()
      await page.locator('.cf-box textarea').fill(FIX)
      assert.ok(await drawerShut(page))
      await noOverflow(page, 'rv-reject-' + scheme)
      await shot(page, `review-reject-390-${scheme}.png`)
      await ctx.close()
      if (scheme === 'dark') {
        const d = await openAt({ colorScheme: 'dark' }, b(), 'rv-dark')
        await row(d.page, 'book/onboarding-guide').evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
        await hideToast(d.page)
        await shot(d.page, 'review-cards-1280-dark.png')
        await d.ctx.close()
      }
    })
  }
}
