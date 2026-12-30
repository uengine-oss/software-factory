// (Q-1229-06) 구현 중 「멈춤」 → 「판단 보류」 · 「재생」, 보류하는 동안 걸린 승인 요청 감추기 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='멈춤' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'
import { questionsExample } from './example.mjs'

export async function holdTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW } = h
  const SYNC = 'notes/offline-sync', LINK = 'notes/share-link-expiry', MARGIN = 'notes/print-margins', GUIDE = 'book/onboarding-guide'
  const HELD = 21, Q = 'A-1205-11', FREE = 'A-1205-02' // 보류 칸 · offline-sync 의 물음 · change 없이 질문에만 걸 요청
  const book = ({ contract = '1.41', held = [], edit } = {}) => {
    const b = toSheet(questionsExample(NOW), { contract })
    held.forEach((k) => { b['변경'].find((r) => r[0] === k)[HELD] = kstIso(NOW - 3 * 3600e3) })
    if (edit) edit(b)
    return b
  }
  const open = async (name, opt, b) => {
    const r = await newPage('hold-' + name, opt, { book: b })
    await signIn(r.page); await boardReady(r.page)
    if (await r.page.locator('#lvList .lv-card').count()) await r.page.locator('[data-view="board"]').first().tap()
    return { ...r, sent: () => r.st.appends.map((a) => a.body.values[0].slice(2, 5)) }
  }
  const card = (page, k) => page.locator(`.kc[data-key="${k}"]`)
  const row = (page, k) => page.locator(`.kc-rv[data-rv-row="${k}"]`)
  const btn = (page, kind, k) => row(page, k).locator(`[data-rv-act="${kind}"]`)
  const inCol = (page, stage, k) => page.locator(`.kb-col[data-stage="${stage}"] .kc[data-key="${k}"]`)
  const bell = (page) => page.locator('#bellBtn').getAttribute('data-count').then(Number)
  const tabN = (page) => page.locator('#spN-asks').textContent().then(Number)
  const listed = (page) => page.$$eval('#asksList .q-card', (n) => n.map((x) => x.dataset.ask))

  await check('멈춤 — 구현 중 카드에서 바로 → 「판단 보류」 열 · 걸린 승인 요청이 종 · 수 · 목록 · 카드에서 숨음 · 재생하면 모두 돌아옴 · 단계 값은 그대로', async () => {
    const { ctx, page, st, sent } = await open('stop', {}, book())
    const before = [await bell(page), await tabN(page)]
    assert.ok((await listed(page)).includes(Q))
    assert.equal(await page.locator(`.ans-slot[data-ans-key="${SYNC}"] > .wt-line`).count(), 1)
    assert.deepEqual(await row(page, SYNC).locator('button').allTextContents(), ['멈춤'])
    await hideToast(page)
    await row(page, SYNC).scrollIntoViewIfNeeded()
    await shot(page, 'hold-before-1280-light.png')
    await btn(page, 'hold', SYNC).click()
    await inCol(page, '판단 보류', SYNC).waitFor()
    assert.deepEqual(sent(), [[SYNC, 'hold', '']])
    assert.equal(await page.locator('#drawer .drawer').evaluateAll((n) => n.every((x) => !x.getClientRects().length)), true, '자세히가 열리지 않는다')
    assert.equal(await card(page, SYNC).locator('[data-held-from]').textContent(), '구현 중에서 멈춤')
    assert.match(await row(page, SYNC).locator('.kc-mk-lead').textContent(), /^작업을 멈춰 뒀어요/)
    assert.deepEqual(await row(page, SYNC).locator('button').allTextContents(), ['재생'], 'Accept · 반려 없음')
    assert.match(await page.locator('.kpi[data-kpi="open"] .kpi-sub').textContent(), /^구현 중 2 · 멈춤 1 · /)
    assert.doesNotMatch(await page.locator('.kpi[data-kpi="review"] .kpi-sub').textContent(), /판단 보류/, '검수 대기에서 온 것만 센다')
    // 걸린 요청이 모든 곳에서 숨음
    assert.deepEqual([await bell(page), await tabN(page)], before.map((n) => n - 1))
    assert.ok(!(await listed(page)).includes(Q))
    assert.equal(await page.locator(`.ans-slot[data-ans-key="${SYNC}"] > .wt-line`).count(), 0)
    assert.equal(await page.locator(`.ask-slot[data-ask-key="${SYNC}"] [data-ask-bell="wait"]`).count(), 0)
    assert.equal(await card(page, SYNC).locator('[data-stale]').count(), 0)
    // 수집기가 처리한 뒤(보류 칸)에도 그대로 · 단계 칸은 구현 중 그대로
    const ev = st.book['받은 사건'].at(-1); ev[5] = kstIso(NOW + 30000); ev[6] = '보류함'
    const r = st.book['변경'].find((x) => x[0] === SYNC)
    r[HELD] = kstIso(NOW)
    assert.equal(r[4], '구현 중')
    await page.clock.fastForward(61000)
    await page.waitForFunction((k) => !document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`), SYNC)
    assert.equal(await inCol(page, '판단 보류', SYNC).count(), 1)
    assert.ok(!(await listed(page)).includes(Q))
    await hideToast(page)
    await row(page, SYNC).scrollIntoViewIfNeeded()
    await shot(page, 'hold-stopped-1280-light.png')
    // 자세히 — 감춘 것을 알림 · Accept 없음
    await card(page, SYNC).click()
    const d = page.locator('#drawer'), note = d.locator('[data-ask-held]')
    assert.match(await note.textContent(), /^보류 중이라 숨긴 승인 요청 1건A-1205-11 오프라인에서/)
    assert.equal(await note.locator('button').count(), 0)
    assert.equal(await d.locator(`.ask-box.wait .q-card`).count(), 0)
    assert.equal(await d.locator('.acts [data-act="accept"]').count(), 0)
    assert.match(await d.locator('.acts [data-act="unhold"]').textContent(), /^재생/)
    assert.match(await d.locator('.acts [data-why="stopped"]').textContent(), /Accept/)
    await page.waitForTimeout(300)
    await shot(page, 'hold-detail-1280-light.png')
    await d.locator('.acts [data-act="unhold"]').click()
    await inCol(page, '구현 중', SYNC).waitFor()
    assert.deepEqual(sent()[1], [SYNC, 'unhold', ''])
    assert.equal(await note.count(), 0)
    assert.equal(await d.locator(`.ask-box.wait .q-card[data-ask="${Q}"]`).count(), 1)
    assert.match(await d.locator('.acts [data-act="hold"]').textContent(), /^멈춤/)
    assert.deepEqual([await bell(page), await tabN(page)], before)
    assert.ok((await listed(page)).includes(Q))
    await ctx.close()
  })

  await check('멈춤 — 다른 곳에서 누른 보류도 다음 읽기에 숨김 · 보류 중에 새로 온 요청은 재생할 때 알림 · 보류 중에 답한 것 · 취소된 것은 다시 나오지 않음', async () => {
    const { ctx, page, st } = await open('sheet', {}, book())
    const r = st.book['변경'].find((x) => x[0] === SYNC), asks = st.book['승인 요청'], ask = asks.find((x) => x[0] === Q)
    const n = await tabN(page)
    r[HELD] = kstIso(NOW)
    const add = (id, title, answer) => { const x = ask.slice(); x[0] = id; x[5] = title; x[8] = answer; x[7] = answer === '승인' ? '예' : '아니오'; if (answer !== '기다림') x[9] = kstIso(NOW); x[18] = ''; asks.splice(1, 0, x) }
    add('A-1205-21', '보류 중에 온 물음', '기다림'); add('A-1205-22', '보류 중에 답한 것', '승인'); add('A-1205-23', '취소된 것', '취소')
    await hideToast(page)
    await page.clock.fastForward(61000)
    await inCol(page, '판단 보류', SYNC).waitFor()
    assert.equal(await tabN(page), n - 1)
    assert.doesNotMatch(await page.locator('#toast, .toast').allTextContents().then((x) => x.join(' ')), /보류 중에 온 물음/)
    r[HELD] = ''
    await page.clock.fastForward(61000)
    await inCol(page, '구현 중', SYNC).waitFor()
    await page.waitForFunction(() => /보류 중에 온 물음/.test(document.body.innerText))
    assert.equal(await tabN(page), n + 1)
    const now = await listed(page)
    assert.deepEqual([Q, 'A-1205-21', 'A-1205-22', 'A-1205-23'].map((x) => now.includes(x)), [true, true, false, false])
    await ctx.close()
  })

  await check('멈춤 — 질문(Q-)에만 걸린 요청도 숨김 · 앞 단계의 보류는 제 열에 두고 요청만 숨김 · 검수 대기에서 온 것은 「보류 풀기」 · Accept 그대로', async () => {
    const b = book({ held: [LINK, GUIDE], edit: (x) => {
      const q = x['질문'][1].slice(); q[0] = 'Q-1205-31'; q[6] = '답하는 중'; q[13] = LINK; q[14] = FREE; x['질문'].push(q)
      x['승인 요청'].find((r) => r[0] === 'A-1205-13')[3] = MARGIN
    } })
    const { ctx, page } = await open('linked', {}, b)
    const ids = await listed(page)
    assert.ok(!ids.includes(FREE) && !ids.includes('A-1205-12') && !ids.includes('A-1205-13'), ids.join(' '))
    assert.ok(ids.includes(Q))
    assert.equal(await inCol(page, 'proposal 검토', MARGIN).locator('[data-held]').textContent(), '보류')
    assert.equal(await card(page, GUIDE).locator('[data-held-from]').textContent(), '검수 대기에서 보류')
    assert.deepEqual(await row(page, GUIDE).locator('button').allTextContents(), ['Accept', '반려', '…'])
    await card(page, LINK).click()
    assert.equal(await page.locator('#drawer [data-ask-held]').getAttribute('data-ask-held'), '2')
    await ctx.close()
  })

  await check('멈춤 — PO 가 아니면 단추 없음 · 보내지 못하면 제 열에 까닭 · 옛 약속 판(보류 칸 없음)도 깨지지 않음', async () => {
    {
      const { ctx, page } = await open('uiux', {}, book({ held: [LINK], edit: (b) => { const me = b['역할'].find((r) => r[0] === 'tester@example.com'); me[2] = false; me[3] = true; me[4] = false } }))
      assert.ok(await row(page, SYNC).isHidden())
      assert.ok(await row(page, LINK).isHidden())
      await ctx.close()
    }
    {
      const { ctx, page } = await open('fail', {}, book())
      await ctx.route(/:append/, (r) => r.fulfill({ status: 400, contentType: 'application/json', body: '{"error":{"code":400,"message":"시험용 고장"}}' }))
      await btn(page, 'hold', SYNC).click()
      await row(page, SYNC).locator('[data-rv-lead="bad"]').waitFor()
      assert.equal(await inCol(page, '구현 중', SYNC).count(), 1)
      assert.ok((await listed(page)).includes(Q))
      await ctx.close()
    }
    {
      const old = book({ contract: '1.30' })
      old['변경'] = old['변경'].map((r) => r.slice(0, HELD))
      const { ctx, page } = await open('old', {}, old)
      assert.equal(await inCol(page, '구현 중', SYNC).count(), 1)
      assert.ok((await listed(page)).includes(Q))
      await ctx.close()
    }
  })

  for (const scheme of ['light', 'dark']) {
    await check('멈춤 — 휴대폰 390 ' + scheme + ': 단추 44px · 넘치지 않음 · 카드 · 자세히', async () => {
      const { ctx, page } = await open('phone-' + scheme, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme }, book({ held: [SYNC] }))
      await hideToast(page)
      for (const [k, kind, name] of [[LINK, 'hold', 'impl'], [SYNC, 'unhold', 'stopped']]) {
        await row(page, k).evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
        const b = await btn(page, kind, k).boundingBox()
        assert.ok(b.height >= 44 && b.x >= 0 && b.x + b.width <= 390, JSON.stringify(b))
        await noOverflow(page, `hold-${name}-${scheme}`)
        await shot(page, `hold-${name}-390-${scheme}.png`)
      }
      await card(page, SYNC).tap()
      await page.locator('#drawer [data-ask-held]').waitFor()
      await page.waitForTimeout(300)
      await noOverflow(page, 'hold-detail-' + scheme)
      await shot(page, `hold-detail-390-${scheme}.png`)
      await ctx.close()
    })
  }
}
