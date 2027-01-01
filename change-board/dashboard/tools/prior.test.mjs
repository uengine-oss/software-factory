// (v1.36 prior-design-trace) 앞선 설계와 이어진 작업 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 지어낸 예시).
//   ONLY='v1.36' node dashboard/tools/test.mjs --shots <폴더>
import assert from 'node:assert/strict'
import { priorExample, constitutionExample } from './example.mjs'

export async function priorTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  const LINK = 'notes/share-link-expiry', TRASH = 'notes/add-trash-bin', HELD = 'notes/tag-colors'
  const start = async (tag, opt, ex = priorExample(NOW)) => {
    const x = await newPage('prior-' + tag, opt)
    x.st.book = toSheet(ex, { contract: '1.36' })
    await signIn(x.page); await boardReady(x.page); await hideToast(x.page)
    return x
  }
  const open = async (page, key) => { if (await page.locator('#drawer').isVisible()) await page.locator('#drawer .close').click(); await page.locator(`.kc[data-key="${key}"]`).click(); await page.locator('#drawer .detail').waitFor() }

  await check('(v1.36) 앞선 설계 — 카드 한 줄 · 왜 다시 나타났나가 맨 위 · 판단마다 그때 정한 것 · 그때 설계를 그 절로 펼침 · 영향받는 요구사항', async () => {
    const { ctx, page } = await start('view')
    assert.equal(await page.locator(`.kc[data-key="${LINK}"] [data-pr-pill]`).textContent(), '앞선 설계 4')
    assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] [data-pr-pill]').textContent(), '앞선 change 1')
    await open(page, LINK)
    const box = page.locator('#drawer .pr-box')
    assert.equal(await box.evaluate((n) => n.children[1].hasAttribute('data-pr-again')), true)
    assert.deepEqual(await box.locator('[data-pr-row]').evaluateAll((n) => n.map((x) => x.dataset.prVerdict)), ['replace', 'extend', 'keep', 'missed', 'unrelated'])
    assert.equal(await box.locator('[data-pr-list] > li').count(), 3)
    assert.match(await box.locator('[data-pr-row="notes/share-link"] .pr-parts').textContent(), /그때 정한 것.*버린 안.*이번에는.*그때 까닭은 지금도 맞나/s)
    assert.equal(await box.locator('[data-pr-row="notes/share-link"] button').count(), 0) // 보드에 없는 change 는 단추가 아니다
    // 요청보다 위 · 같은 말을 두 번 하지 않음
    assert.equal(await page.evaluate(() => !!document.querySelector('#drawer [data-panel="proposal"] .d-fold[data-fold="prior"] .pr-box')), true)
    assert.equal(await page.locator('#drawer .ck-found', { hasText: '다시 보이지 않아야' }).count(), 0)
    assert.equal(await page.locator('#drawer .tab[data-doc^="prior:"]').count(), 0)
    await box.scrollIntoViewIfNeeded(); await page.waitForTimeout(300)
    await shot(page, 'prior-1280-light.png')
    // 사본에서 — 가리킨 절로
    await box.locator('[data-pr-doc="notes/share-link"] > summary').click()
    const body = box.locator('[data-pr-doc="notes/share-link"] .pr-body')
    await body.locator('.pr-hit').waitFor()
    assert.equal(await body.locator('.pr-hit').textContent(), '2. 링크는 거두기 전까지 살아 있다')
    assert.match(await body.locator('.pr-path a').getAttribute('href'), /^https:\/\/github\.com\/.+\/blob\/HEAD\/openspec\/changes\/archive\/2026-10-14-share-link\/design\.md$/)
    await page.waitForTimeout(200); await shot(page, 'prior-doc-1280-light.png')
    // 보드에 있는 change 의 문서에서
    await box.locator('[data-pr-doc="notes/add-trash-bin"] > summary').click()
    await box.locator('[data-pr-doc="notes/add-trash-bin"] .pr-body .md').waitFor()
    // 실어 오지 않은 것은 자리만
    await box.locator('[data-pr-rest] > summary').click()
    await box.locator('[data-pr-doc="notes/note-permission"] > summary').click()
    assert.match(await box.locator('[data-pr-doc="notes/note-permission"] .pr-body').textContent(), /저장소의 이 자리에/)
    await box.locator('[data-pr-specs] > summary').click()
    assert.equal(await box.locator('[data-pr-item]').count(), 2)
    await ctx.close()
  })

  await check('(v1.36) 이어 간 작업 — 앞선 change 를 눌러 열면 거꾸로 이 change 가 보이고 다시 돌아온다', async () => {
    const { ctx, page } = await start('next')
    await open(page, LINK)
    await page.locator(`#drawer [data-pr-open="${TRASH}"]`).click()
    await page.locator(`#drawer .detail[data-key="${TRASH}"]`).waitFor()
    const next = page.locator('#drawer [data-pr-next="1"]')
    assert.match(await next.textContent(), /이 설계를 이어 간 작업 1개넓힘공유 링크에 만료일 두기구현 중/)
    await shot(page, 'prior-next-1280-light.png')
    await next.locator(`[data-pr-open="${LINK}"]`).click()
    await page.locator(`#drawer .detail[data-key="${LINK}"]`).waitFor()
    await ctx.close()
  })

  await check('(v1.36) 스펙 문서 — 요구사항 끝에 온 곳 · 기계가 쓰는 주석은 보이지 않음', async () => {
    const { ctx, page } = await start('spec')
    await open(page, LINK)
    await page.locator('#drawer .tab[data-doc="spec"]').click()
    const doc = page.locator('#drawer .d-panel:not([hidden]) .doc-panel')
    await doc.locator('[data-sk-from]').first().waitFor()
    assert.deepEqual(await doc.locator('[data-sk-from]').evaluateAll((n) => n.map((x) => x.dataset.skFrom)), ['share-link', 'share-link share-revoke'])
    assert.doesNotMatch(await doc.textContent(), /<!--|base:/)
    await doc.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
    await shot(page, 'prior-spec-1280-light.png')
    await ctx.close()
  })

  await check('(v1.36) 관문 — 조사가 끝나지 않은 change 는 접수에 머물고 spec · design 승인을 열지 않는다', async () => {
    const { ctx, page } = await start('hold')
    await open(page, HELD)
    assert.match(await page.locator('#drawer .d-stage-desc').textContent(), /앞선 설계를 조사하는 중/)
    assert.deepEqual(await page.locator('#drawer .appr-list li').evaluateAll((n) => n.map((x) => x.dataset.state)), ['done', 'hold', 'hold'])
    assert.equal(await page.locator('#drawer [data-appr-act]').count(), 0)
    const list = page.locator('[data-kpi="gate"] .num')
    assert.equal(parseInt(await list.textContent(), 10), await page.evaluate(() => [...document.querySelectorAll('.kc[data-key]')].filter((n) => ['접수', 'proposal 검토', 'spec 검토', 'design 검토'].includes(window.__cb.state.changes.find((c) => c.key === n.dataset.key).stage)).length) - 1) // 조사를 기다리는 것은 승인 기다림이 아니다
    const count = parseInt(await list.textContent(), 10), sub = await page.locator('[data-kpi="gate"] .kpi-sub').textContent()
    assert.match(sub, / · 조사 중 1$/)
    assert.equal(sub.replace(/ · 조사 중.*/, '').match(/\d+/g).reduce((a, b) => a + +b, 0), count) // 아래 줄의 합 = 큰 수
    await page.locator('#drawer .close').click(); await page.locator('[data-kpi="gate"]').click()
    assert.equal(parseInt(await page.locator('.lv-chip[data-stage="@gate"] .num').textContent(), 10), count)
    assert.equal(await page.locator('#lvList').getByText('태그에 색 고르기').count(), 0)
    await ctx.close()
    const failed = priorExample(NOW), f = failed.snapshot.changes.find((c) => c.key === HELD)
    f.prior = { ...f.prior, state: '조사하지 못함' }
    const y = await start('failed', {}, failed) // 저절로 풀리지 않으니 「조사하는 중」이라고 하지 않는다
    await open(y.page, HELD)
    assert.match(await y.page.locator('#drawer .d-stage-desc').textContent(), /조사하지 못함 — 작업자가 다시/)
    assert.match(await y.page.locator('#drawer [data-why="prior"]').first().textContent(), /조사하지 못함/)
    await y.ctx.close()
    const old = await start('old', {}, constitutionExample(NOW)) // 옛 시트 — 칸이 없으면 예전 그대로
    await open(old.page, LINK)
    assert.equal(await old.page.locator('.pr-box, [data-pr-pill]').count(), 0)
    await old.ctx.close()
  })

  await check('(v1.36) 화면 폭과 밝기 — 1280 어둡게 · 390 밝게 · 어둡게', async () => {
    const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page } = await start(tag, opt)
      await open(page, LINK)
      const box = page.locator('#drawer .pr-box')
      await box.evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(400)
      await noOverflow(page, 'prior-' + tag)
      await shot(page, `prior-${tag}.png`)
      await box.locator('[data-pr-doc="notes/share-link"] > summary').click()
      await box.locator('.pr-hit').waitFor()
      await box.locator('[data-pr-doc="notes/share-link"]').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(200)
      await noOverflow(page, 'prior-doc-' + tag)
      await shot(page, `prior-doc-${tag}.png`)
      await ctx.close()
    }
  })
}
