// (v1.39 change-prompts) 프롬프트와 호출 흐름 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 지어낸 예시).
//   ONLY='v1.39' node dashboard/tools/test.mjs --shots <폴더>
import assert from 'node:assert/strict'
import { promptsExample, priorExample } from './example.mjs'

export async function promptsTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  const KEY = 'notes/meeting-digest'
  const start = async (tag, opt, ex = promptsExample(NOW)) => {
    const x = await newPage('prompts-' + tag, opt)
    x.st.book = toSheet(ex, { contract: '1.39' })
    await signIn(x.page); await boardReady(x.page); await hideToast(x.page)
    return x
  }
  const open = async (page, key) => { if (await page.locator('#drawer').isVisible()) await page.locator('#drawer .close').click(); await page.locator(`.kc[data-key="${key}"]`).click(); await page.locator('#drawer .detail').waitFor() }

  await check('(v1.39) 카드 — 모델을 쓰는 change 에만 「프롬프트 N」, 누르지 않는 표시', async () => {
    const { ctx, page } = await start('card')
    const pill = page.locator(`.kc[data-key="${KEY}"] [data-pm-pill]`)
    assert.equal(await pill.textContent(), '프롬프트 4')
    assert.equal(await pill.evaluate((n) => n.tagName + n.tabIndex), 'SPAN-1')
    assert.equal(await page.locator('.kc[data-key="book/release-notes"] [data-pm-pill]').textContent(), '프롬프트 읽기 실패')
    assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] [data-pm-pill]').count(), 0)
    await page.locator(`.kc[data-key="${KEY}"]`).scrollIntoViewIfNeeded(); await page.waitForTimeout(200)
    await shot(page, 'prompts-card-1280-light.png')
    await ctx.close()
  })

  await check('(v1.39) 흐름 그림 — 나란한 호출은 한 줄 · 사람 자리 · 이은 선 · 호출을 펼치면 넣는 것 · 받는 것 · 전문 · 달라진 곳', async () => {
    const { ctx, page } = await start('flow')
    await open(page, KEY)
    const box = page.locator('#drawer .pm-box')
    await box.locator('[data-pm-node]').first().waitFor()
    assert.deepEqual(await box.locator('.pm-row').evaluateAll((n) => n.map((r) => [...r.children].map((x) => x.dataset.pmNode))), [['summarize'], ['owners', 'dates'], ['confirm'], ['merge']])
    assert.equal(await box.locator('[data-pm-node="confirm"]').evaluate((n) => n.tagName), 'DIV')
    await page.waitForFunction(() => document.querySelectorAll('#drawer [data-pm-wire]').length === 5)
    assert.equal(await box.locator('.pm-panel').isVisible(), false)
    await box.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(300)
    await shot(page, 'prompts-flow-1280-light.png')
    const node = box.locator('[data-pm-node="summarize"]')
    await node.click()
    assert.equal(await node.getAttribute('aria-expanded'), 'true')
    const panel = box.locator('.pm-panel')
    assert.match(await panel.locator('[data-pm-in]').textContent(), /회의 자료의 제목과 본문.*하나에 8,000자/)
    assert.match(await panel.locator('.pm-kv').textContent(), /1,200 토큰.*server\/lib\/digest\.js · summarize.*하나씩 나눠/s)
    assert.match(await panel.locator('[data-pm-text="p1"]').textContent(), /^자료 하나를 읽고.*"left"/s)
    assert.match(await panel.locator('.pm-words a').getAttribute('href'), /^https:\/\/github\.com\/example-org\/notes-app\/blob\/a{40}\/prompts\/digest\/summarize\.md$/)
    await panel.getByRole('radio', { name: '변경 내용' }).click()
    assert.deepEqual(await panel.locator('[data-pm-line="ins"], [data-pm-line="del"]').evaluateAll((n) => n.map((x) => x.dataset.pmLine)), ['del', 'ins', 'del', 'ins'])
    await node.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
    await shot(page, 'prompts-diff-1280-light.png')
    await panel.getByRole('radio', { name: '영어' }).click()
    assert.match(await panel.locator('[data-pm-text="p2"]').textContent(), /^Read one document/)
    assert.equal(await panel.getByRole('radio', { name: '변경 내용' }).count(), 0) // 그대로인 것에는 견줄 것이 없다
    await panel.locator('.pm-fold > summary').click()
    assert.match(await panel.locator('.pm-fold [data-pm-text="p3"]').textContent(), /required/)
    await box.locator('[data-pm-node="owners"]').click()
    assert.match(await panel.locator('[data-pm-text="p4"]').textContent(), /<b>없으면<\/b>/) // 전문은 글자 그대로
    await box.locator('[data-pm-node="dates"]').click()
    assert.match(await panel.locator('.pm-words').textContent(), /DATE_PROMPT/)
    await box.locator('[data-pm-node="dates"]').click()
    assert.equal(await panel.isVisible(), false)
    assert.equal(await page.locator('#drawer .tab[data-doc^="prompt"]').count(), 0) // 문서 탭에는 나오지 않는다
    await ctx.close()
  })

  await check('(v1.39) 실제로 부른 기록 — 나란한 호출의 막대가 겹침 · 끊긴 것과 다시 부른 것 · 넣은 글과 받은 답 · 토큰', async () => {
    const { ctx, page } = await start('run')
    await open(page, KEY)
    const box = page.locator('#drawer .pm-box'), run = box.locator('[data-pm-run]')
    await run.waitFor()
    assert.match(await run.locator('.pm-run-sum').textContent(), /자료 셋을 정리해 합친다.*호출 5번 · 12\.5초 · 입력 8,850 토큰 · 출력 4,290 토큰\(추론 2,040\)/)
    assert.deepEqual(await run.locator('[data-pm-span]').evaluateAll((n) => n.map((x) => x.dataset.status)), ['ok', 'ok', 'cut', 'ok', 'ok', 'ok'])
    const bars = await run.locator('.pm-bar i').evaluateAll((n) => n.map((x) => { const r = x.getBoundingClientRect(); return [r.left, r.right] }))
    assert.ok(bars[1][1] > bars[3][0] && bars[4][0] >= bars[2][1] - 1, '나란한 것은 겹치고 다시 부른 것은 뒤에 온다')
    await run.locator('[data-pm-span="b100000000000002"] > details > summary').click()
    const cut = run.locator('[data-pm-span="b100000000000002"] .pm-s-body')
    assert.match(await cut.textContent(), /출력 한도에 닿아.*1,200 \/ 한도 1,200 \(추론 860\).*자료: 설비 점검표.*2번 펌/s)
    await run.locator('[data-pm-span="b100000000000004"] > details > summary').click()
    assert.match(await run.locator('[data-pm-span="b100000000000004"] .pm-s-body').textContent(), /「자료마다 정리 2」 다시 호출했어요/)
    await run.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
    await shot(page, 'prompts-run-1280-light.png')
    await box.locator('[data-pm-node="summarize"]').click() // 흐름에서 그 호출의 기록으로
    const to = box.locator('[data-pm-to-run]')
    assert.equal(await to.textContent(), '4번 호출한 기록 보기')
    await to.click()
    assert.equal(await run.locator('.hit').count(), 4)
    await ctx.close()
  })

  await check('(v1.39) 본문이 없는 기록 · 비공개 저장소 · 읽지 못한 기록 · 전문이 없는 화면 · 옛 시트', async () => {
    const ex = promptsExample(NOW), rows = ex.docs[KEY], first = rows.find((d) => d.doc === 'prompts'), view = JSON.parse(first.body)
    view.texts[4].state = 'gone'; view.features[0].steps[2].state = 'gone'; view.lacks = ['merge — 모델이 비어 있음', 'dates — 넣는 것이 비어 있음']; view.texts[0].cut = 120000; first.body = JSON.stringify(view)
    const whole = JSON.parse(rows.find((d) => d.doc === 'prompt-run').body + rows.find((d) => d.doc === 'prompt-run+2').body)
    whole.trace.spans.forEach((s) => { s.body = null; if (s.kind === 'call') s.attributes['shop.body'] = 'off' })
    ex.docs[KEY] = rows.filter((d) => !d.doc.startsWith('prompt-run') && d.doc !== 'prompt:p5').concat([{ doc: 'prompt-run', body: JSON.stringify(whole) }])
    ex.snapshot.changes.find((c) => c.key === KEY).prompts.lacks = 2
    const { ctx, page } = await start('edge', {}, ex)
    assert.equal(await page.locator(`.kc[data-key="${KEY}"] [data-pm-pill]`).textContent(), '프롬프트 4 · 확인 필요')
    await open(page, KEY)
    assert.match(await page.locator('#drawer [data-pm-lacks="2"]').textContent(), /틀린 곳이 2개.*merge — 모델이 비어 있음/s)
    await page.locator('#drawer [data-pm-node="summarize"]').click()
    assert.match(await page.locator('#drawer [data-pm-cut="p1"]').textContent(), /앞부분 120,000자만/)
    await page.locator('#drawer .pm-box').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
    await shot(page, 'prompts-lacks-1280-light.png')
    await page.locator('[data-pm-span="b100000000000001"] > details > summary').click()
    assert.match(await page.locator('[data-pm-span="b100000000000001"] [data-pm-nobody]').textContent(), /저장하지 않은 기록/)
    await page.locator('#drawer [data-pm-node="dates"]').click()
    assert.match(await page.locator('#drawer .pm-panel').textContent(), /코드에서 못 찾음.*코드에서 이 프롬프트를 찾지 못했어요/s)
    await open(page, 'book/onboarding-guide')
    assert.match(await page.locator('#drawer .pm-box').textContent(), /고객사 비공개 저장소.*안내 글 초안쉬운 말로 고치기/)
    await open(page, 'book/release-notes')
    assert.match(await page.locator('#drawer .pm-box').textContent(), /읽지 못했어요/)
    await page.locator('#drawer .close').click()
    await page.evaluate(() => { location.hash = '' })
    const done = page.locator('.kc[data-key="notes/dark-theme-tokens"]')
    if (await done.count()) { await done.click(); await page.locator('#drawer [data-pm-none]').waitFor(); assert.match(await page.locator('#drawer .pm-box').textContent(), /작업 완료 후 보드에 추가한 기록/) }
    await ctx.close()
    const old = await start('old', {}, priorExample(NOW))
    assert.equal(await old.page.locator('[data-pm-pill]').count(), 0)
    await open(old.page, 'notes/keyboard-shortcuts')
    assert.equal(await old.page.locator('.pm-box').count(), 0)
    await old.ctx.close()
  })

  await check('(v1.39) 코드의 프롬프트만 바뀌면(바뀐 때는 그대로) 열어 본 카드도 새 전문을 읽는다 — 그대로면 다시 읽지 않는다', async () => {
    const ex = promptsExample(NOW), card = ex.snapshot.changes.find((c) => c.key === KEY), text = () => page.locator('#drawer .pm-panel [data-pm-text="p1"]').textContent()
    card.prompts.mark = 'aaaa'
    const { ctx, page, st } = await start('mark', {}, ex)
    const look = async () => { await open(page, KEY); const n = page.locator('#drawer [data-pm-node="summarize"]'); await n.waitFor(); if (await n.getAttribute('aria-expanded') === 'false') await n.click(); return text() }
    const old = await look()
    ex.docs[KEY].find((d) => d.doc === 'prompt:p1').body = '새로 고친 전문'
    st.book = toSheet(ex, { contract: '1.39' })
    assert.equal(await look(), old) // 지문이 같으면 읽은 것을 쓴다
    card.prompts.mark = 'bbbb'
    st.book = toSheet(ex, { contract: '1.39' })
    await page.locator('#drawer .close').click()
    await page.locator('#refreshBtn').click()
    await page.waitForTimeout(1200)
    assert.equal(await look(), '새로 고친 전문')
    await ctx.close()
  })

  await check('(v1.39) 화면 폭과 밝기 — 1280 어둡게 · 390 밝게 · 어둡게', async () => {
    const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page } = await start(tag, opt)
      await open(page, KEY)
      const box = page.locator('#drawer .pm-box')
      await box.locator('[data-pm-node]').first().waitFor()
      await box.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(400)
      await noOverflow(page, 'prompts-flow-' + tag)
      await shot(page, `prompts-flow-${tag}.png`)
      await box.locator('[data-pm-node="summarize"]').click()
      await box.getByRole('radio', { name: '변경 내용' }).click()
      await box.locator('.pm-panel').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
      await noOverflow(page, 'prompts-diff-' + tag)
      await shot(page, `prompts-diff-${tag}.png`)
      await box.locator('[data-pm-span="b100000000000002"] > details > summary').click()
      await box.locator('[data-pm-run]').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
      await noOverflow(page, 'prompts-run-' + tag)
      await shot(page, `prompts-run-${tag}.png`)
      await ctx.close()
    }
  })
}
