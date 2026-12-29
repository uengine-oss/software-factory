// (v1.35 spec-kit-constitution) 컨스티튜션 칸 · 시작하기 전에 확인한 것 · Spec Kit 꼴 스펙 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 지어낸 예시).
//   ONLY='v1.35' node dashboard/tools/test.mjs --shots <폴더>
import assert from 'node:assert/strict'
import { constitutionExample } from './example.mjs'

export async function constitutionTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  const LINK = 'notes/share-link-expiry', TABLE = 'notes/note-tables'
  const book = (ex, opt) => toSheet(ex, { contract: '1.35', ...opt })
  const start = async (tag, opt, ex = constitutionExample(NOW), sheet) => {
    const x = await newPage('rules-' + tag, opt)
    x.st.book = book(ex, sheet)
    await signIn(x.page); await boardReady(x.page); await hideToast(x.page)
    return x
  }

  await check('(v1.35) 컨스티튜션 — 저장소마다 원칙 · 초안 표시 · 바탕 이어받기 · 고친 이력 · 원칙에 의견 = 새 요청 한 줄', async () => {
    const { ctx, page, st } = await start('view')
    await page.locator('#spTab-rules').click()
    assert.deepEqual(await page.locator('#rulesView .ru-rule').evaluateAll((n) => n.map((x) => x.dataset.ruRule)), ['P1', 'P2', 'P3'])
    assert.equal(await page.locator('.ru-top [data-ru-state]').getAttribute('data-ru-state'), '확정')
    assert.equal(await page.locator('[data-ru-note]').count(), 0)
    assert.equal(await page.locator('[data-ru-log] li').count(), 2)
    await shot(page, 'rules-1280-light.png')
    await page.locator('[data-ru-repo="book"]').click()
    assert.match(await page.locator('[data-ru-note]').textContent(), /초안.*막지 않아요/)
    assert.match(await page.locator('[data-ru-base="notes"] summary').first().textContent(), /원칙 3개를 이어받아요/)
    assert.match(page.url(), /cr=book/)
    await page.locator('[data-ru-repo="tools"]').click()
    assert.match(await page.locator('[data-ru-none="tools"]').textContent(), /아직 컨스티튜션이 없어요/)
    // 의견 — 저장소와 원칙이 채워진 새 요청 창, 보내면 propose 한 줄
    await page.locator('[data-ru-repo="book"]').click()
    await page.locator('[data-ru-say="B2"]').click()
    const ta = page.locator('#nrText')
    assert.match(await ta.inputValue(), /^컨스티튜션\(book\) B2 「따라 할 수 있게 쓴다」에 대한 의견: $/)
    assert.equal(await page.locator('#nrRepo').inputValue(), 'book')
    await ta.press('End'); await ta.pressSequentially('사진도 넣어요')
    const n = st.appends.length
    await page.locator('#nrSend').click()
    await page.waitForFunction((k) => document.querySelector('#newDrawer').hidden || k < 0, n)
    const row = st.appends[n].body.values[0]
    assert.equal(row[3], 'propose')
    assert.match(row[4], /컨스티튜션\(book\) B2 .*사진도 넣어요/s)
    await ctx.close()
  })

  await check('(v1.35) 구현 전 확인 — 카드 한 줄 · 자세히 위쪽의 가정 · 모르는 것 · 찾은 것 · 가정에 의견 = 피드백 한 줄', async () => {
    const { ctx, page, st } = await start('check')
    const card = page.locator(`.kc[data-key="${LINK}"]`)
    assert.equal(await card.locator('[data-ck]').textContent(), '확인: 물을 것 1')
    assert.equal(await page.locator(`.kc[data-key="${TABLE}"] [data-ck]`).textContent(), '가정 2 · 모르는 것 1')
    await card.click()
    const box = page.locator('#drawer .ck-box')
    assert.equal(await box.locator('[data-ck-list="a"] > li').count(), 4)
    assert.match(await box.locator('[data-ck-list="a"] > li').nth(1).textContent(), /되돌리기 어려움/)
    assert.match(await box.locator('[data-ck-list="q"]').textContent(), /답이 올 때까지 — /)
    assert.equal(await box.locator('details.ck-found').getAttribute('open'), '')
    // 요청보다 위에 있다
    assert.equal(await page.evaluate(() => { const a = document.querySelector('#drawer .ck-box'), b = document.querySelector('#drawer .req-body'); return !!(a.compareDocumentPosition(b) & 4) }), true)
    await page.waitForTimeout(400)
    await shot(page, 'check-1280-light.png')
    await box.locator('[data-ck-say="A1"]').click()
    const ta = page.locator('#drawer .fb-box textarea')
    await page.waitForFunction(() => document.activeElement && document.activeElement.tagName === 'TEXTAREA')
    assert.match(await ta.inputValue(), /^가정 A1 「만료 기간을 .*」 — 그게 아니라 $/)
    await ta.pressSequentially('7일이에요')
    const n = st.appends.length
    await page.locator('#drawer [data-fb-send]').click()
    await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg')?.textContent || ''))
    assert.deepEqual(st.appends[n].body.values[0].slice(2, 4), [LINK, 'feedback'])
    assert.match(st.appends[n].body.values[0][4], /가정 A1 .*7일이에요$/)
    await ctx.close()
  })

  await check('(v1.35) Spec Kit 꼴 스펙 — 한국어 풀이 · 우선순위 · 가정으로 바로 가기 · 옛 꼴은 그대로', async () => {
    const { ctx, page } = await start('spec')
    await page.locator(`.kc[data-key="${TABLE}"]`).click()
    await page.locator('#drawer .tab[data-doc="spec:note-archive"]').click()
    const doc = page.locator('#drawer .doc-panel')
    assert.equal(await doc.locator('h1').textContent(), '노트 보관함')
    assert.match(await doc.locator('.sk-story').first().textContent(), /^이야기 1 다 쓴 노트를 보관함으로 옮긴다 P1$/)
    assert.match(await doc.locator('h2').first().textContent(), /User Scenarios & Testing사용자 이야기와 확인/)
    assert.equal(await doc.locator('.sk-given').count(), 3)
    assert.equal(await doc.locator('[data-sk-first]').textContent(), '먼저 볼 것: 가정 2개 · 모르는 것 1개')
    await doc.evaluate((n) => n.scrollIntoView())
    await page.waitForTimeout(300)
    await shot(page, 'spec-1280-light.png')
    await page.locator('#drawer .close').click()
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await page.locator('#drawer .tab[data-doc^="spec:"]').first().click()
    assert.equal(await doc.locator('[data-sk-first]').count(), 0)
    await ctx.close()
  })

  await check('(v1.35) 역할이 없거나 옛 시트면 — 의견 단추를 닫고, 칸과 탭이 없으면 예전 그대로', async () => {
    const ex = constitutionExample(NOW)
    ex.roles = [['other@example.com', '다른 사람', true, true, true]]
    let { ctx, page } = await start('role', {}, ex)
    await page.locator('#spTab-rules').click()
    assert.equal(await page.locator('[data-ru-say="P1"]').isDisabled(), true)
    await page.locator('#spTab-changes').click()
    await page.locator(`.kc[data-key="${LINK}"]`).click()
    await page.locator('#drawer .ck-box').waitFor()
    assert.equal(await page.locator('#drawer .ck-say').count(), 0)
    await ctx.close()
    const old = constitutionExample(NOW)
    old.snapshot.changes.forEach((c) => { delete c.preflight })
    ;({ ctx, page } = await start('old', {}, old, { constitutions: false }))
    assert.equal(await page.locator('#spTab-rules').count(), 0)
    assert.equal(await page.locator('[data-ck]').count(), 0)
    await ctx.close()
  })

  await check('(v1.35) 화면 폭과 밝기 — 1280 어둡게 · 390 밝게 · 어둡게', async () => {
    const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page } = await start(tag, opt)
      await page.locator('#spTab-rules').click()
      await page.locator('[data-ru-repo="book"]').click()
      await noOverflow(page, 'rules-' + tag)
      await shot(page, `rules-${tag}.png`)
      await page.locator('#spTab-changes').click()
      await page.locator(`.kc[data-key="${LINK}"]`).click()
      await page.locator('#drawer .ck-box').waitFor()
      await page.waitForTimeout(400)
      await noOverflow(page, 'check-' + tag)
      await shot(page, `check-${tag}.png`)
      await page.locator('#drawer .close').click()
      await page.locator(`.kc[data-key="${TABLE}"]`).click()
      await page.locator('#drawer .tab[data-doc="spec:note-archive"]').click()
      await page.locator('#drawer .doc-panel').evaluate((n) => n.scrollIntoView())
      await page.waitForTimeout(300)
      await noOverflow(page, 'spec-' + tag)
      await shot(page, `spec-${tag}.png`)
      await ctx.close()
    }
  })
}
