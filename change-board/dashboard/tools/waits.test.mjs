// (v1.30 · 2026-12-26 change-impact-hold) 기다림 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='기다림' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 시트 「기다림」 칸 → 카드 아래 한 줄 · 앞 작업의 「기다리는 것 N개」 · 서로 오가기 · 자세히(까닭 · 시작 시각 · 풀기) · 「멈춘 듯」 억제 · Accept 닫힘 ·
// unwait 한 줄(처리 중 · 결과) · 역할 · 옛 수집기/옛 시트 · 종 알림 한 번 · 앞 작업 버려짐 · 목록 보기 · 미리 보기 · 1280/390 밝게/어둡게.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { waitsExample } from './example.mjs'

export async function waitsTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp, buildScript } = h
  const SYNC = 'notes/offline-sync', LINK = 'notes/share-link-expiry', TABLE = 'notes/note-tables', KEYS = 'notes/keyboard-shortcuts', TRASH = 'notes/add-trash-bin'
  const book = (ex, contract = '1.30') => toSheet(ex, { contract })
  const card = (page, key) => page.locator(`.kc[data-key="${key}"]`)
  const lines = (page, key) => page.locator(`.kb-li:has(> .kc[data-key="${key}"]) > .wt-line`)
  const title = async (page) => (await page.locator('#drawerTitle .sub').textContent()).trim()

  await check('(v1.30) 기다림 — 카드 아래 한 줄 · 앞 작업의 「기다리는 것 N개」 · 서로 오가기 · 자세히의 까닭과 시각 · 「멈춘 듯」 대신', async () => {
    const { ctx, page, st } = await newPage('waits')
    st.book = book(waitsExample(NOW))
    const head = st.book['변경'][0]
    assert.equal(head[head.length - 1], '기다림', '약속 1.30 — 맨 끝에 덧붙인 칸')
    await signIn(page)
    await boardReady(page)
    // 종: 새 기다림을 까닭과 함께 한 번
    await page.clock.runFor(11000) // 승인 요청 알림이 먼저 — 그 뒤에
    assert.match(await page.locator('#toast').textContent(), /^대기 중 — .*까닭: .* 외 1건/)
    assert.match(await page.locator('#bellBtn').getAttribute('title'), /앞 작업을 기다리는 change 2/)
    const link = lines(page, LINK)
    assert.equal(await link.count(), 1)
    assert.equal(await link.textContent(), '대기 중 — 오프라인에서 쓰고 다시 연결되면 맞추기의 설계 승인을 기다림')
    assert.match(await link.getAttribute('title'), /까닭: 노트를 문단 단위로/)
    assert.match(await lines(page, TABLE).textContent(), /의 병합을 기다림$/)
    assert.equal(await lines(page, SYNC).textContent(), '이 작업을 기다리는 것 2개')
    assert.match(await lines(page, KEYS).textContent(), /^영향 알림 — 오프라인에서/)
    // 기다리느라 조용한 카드는 「멈춘 듯」이 아니다
    assert.equal(await card(page, LINK).locator('[data-stale]').count(), 0)
    assert.match(await card(page, LINK).locator('.kc-now').textContent(), /^기다리기 전 /)
    await hideToast(page)
    await link.evaluate((n) => n.scrollIntoView({ block: 'center' }))
    await shot(page, 'waits-board-1280.png')
    // 누르면 앞 작업 → 기다리는 것 목록 → 되돌아옴
    await link.click()
    assert.equal(await title(page), SYNC)
    const by = page.locator('#drawer .wt-by li')
    assert.equal(await by.count(), 2)
    await shot(page, 'waits-ahead-1280.png')
    await page.locator(`#drawer [data-wt-open="${LINK}"]`).click()
    assert.equal(await title(page), LINK)
    const box = page.locator('#drawer .wt-item')
    assert.match(await box.locator('.wt-why').textContent(), /^까닭 노트를 문단 단위로/)
    assert.match(await box.locator('.wt-foot').textContent(), /부터 · 40분 전지금 풀기$/)
    await shot(page, 'waits-detail-1280.png')
    // 두 번째로 읽을 때는 다시 알리지 않는다
    await page.reload()
    await boardReady(page)
    await page.clock.runFor(11000)
    assert.equal(await page.locator('#toast', { hasText: '대기 중' }).isVisible(), false)
    await ctx.close()
  })

  await check('(v1.30) 기다림 — Accept 는 까닭을 보이고 닫힘 · 「지금 풀기」가 unwait 한 줄 · 처리 중 → 풀림 · 앞 작업 버려짐은 노란 줄', async () => {
    const { ctx, page, st } = await newPage('waits-act')
    const ex = waitsExample(NOW)
    const t = ex.snapshot.changes.find((c) => c.key === TRASH)
    t.waits = [{ id: 'W-1205-04', mode: 'wait', on: SYNC, until: 'merge', at: kstIso(NOW - 600000), why: '지운 노트를 담는 자리가 새 저장 구조에 달림', stuck: null },
      { id: 'W-1205-05', mode: 'wait', on: 'notes/emoji-reactions', until: 'merge', at: kstIso(NOW - 600000), why: '반응도 함께 되살려야 함', stuck: 'dropped' }]
    st.book = book(ex)
    await signIn(page)
    await boardReady(page)
    const ln = lines(page, TRASH)
    assert.match(await ln.getAttribute('class'), /\bstuck\b/)
    assert.match(await ln.textContent(), /외 1 · 앞 작업 버려짐$/)
    await card(page, TRASH).click()
    const acts = page.locator('#drawer .acts')
    assert.equal(await acts.locator('[data-act="accept"]').isDisabled(), true)
    assert.match(await acts.locator('[data-why="accept"]').textContent(), /대기 중이에요 — .*병합을 기다림\(까닭: 지운 노트를/)
    assert.equal(await acts.locator('[data-act="hold"]').count(), 1, '보류와 따로')
    const n = st.appends.length
    await page.locator('#drawer [data-unwait="W-1205-04"]').click()
    await page.locator('[data-confirm="cancel"]').click()
    assert.equal(st.appends.length, n, '취소하면 보내지 않음')
    await page.locator('#drawer [data-unwait="W-1205-04"]').click()
    await page.locator('[data-confirm="ok"]').click()
    await page.locator('#drawer .wt-box .act-msg').waitFor()
    assert.equal(st.appends.length, n + 1)
    const row = st.appends[n].body.values[0]
    assert.deepEqual(row.slice(2), [TRASH, 'unwait', 'wait=W-1205-04'])
    assert.equal(await page.locator('#drawer [data-unwait="W-1205-04"]').textContent(), '처리 중…')
    assert.equal(await page.locator('#drawer [data-unwait="W-1205-05"]').textContent(), '지금 풀기')
    // 수집기가 풀고 난 시트 — 둘 다 풀리면 줄이 사라지고 Accept 가 열린다
    t.waits = []
    const evs = st.book['받은 사건']
    st.book = book(ex); st.book['받은 사건'] = evs
    const last = evs[evs.length - 1]; last[5] = kstIso(NOW + 60000); last[6] = '기다림 풀음 — ' + SYNC
    await page.clock.runFor(61000)
    await ln.waitFor({ state: 'detached' })
    await page.locator('#drawer .acts [data-act="accept"]:not([disabled])').waitFor()
    assert.equal(await page.locator('#drawer .wt-item').count(), 0)
    await ctx.close()
  })

  await check('(v1.30) 기다림 — PO 가 아니면 · 옛 수집기(1.29)면 풀기 단추 없음 · 칸이 없는 옛 시트는 예전 그대로 · 꼴이 틀린 줄은 버림', async () => {
    for (const [tag, contract, poOff] of [['old', '1.29', false], ['role', '1.30', true]]) {
      const { ctx, page, st } = await newPage('waits-' + tag)
      const ex = waitsExample(NOW)
      if (poOff) ex.roles = [['tester@example.com', '하윤', false, true, false]]
      st.book = book(ex, contract)
      await signIn(page)
      await boardReady(page)
      await card(page, LINK).click()
      assert.equal(await page.locator('#drawer .wt-item').count(), 1)
      await page.locator('#drawer .act-row').waitFor()
      assert.equal(await page.locator('#drawer [data-unwait]').count(), 0, tag)
      await ctx.close()
    }
    const { ctx, page, st } = await newPage('waits-nocol')
    const ex = waitsExample(NOW)
    st.book = book(ex)
    const i = st.book['변경'][0].indexOf('기다림')
    st.book['변경'].forEach((r) => { if (r[0] === TABLE) r[i] = '대기 · 번호아님 · x · merge' })
    await signIn(page)
    await boardReady(page)
    assert.equal(await lines(page, TABLE).count(), 0)
    assert.equal(await lines(page, SYNC).textContent(), '이 작업을 기다리는 것 1개')
    st.book['변경'] = st.book['변경'].map((r) => r.slice(0, i))
    await page.reload()
    await boardReady(page)
    assert.equal(await page.locator('.wt-line').count(), 0)
    assert.equal(await card(page, LINK).locator('[data-stale]').count(), 1, '예전처럼 「멈춘 듯」')
    await ctx.close()
  })

  await check('(v1.30) 기다림 — 1280 어둡게 · 휴대폰 390 밝게 · 어둡게 · 목록 보기 · 스냅숏 미리 보기', async () => {
    const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page, st } = await newPage('waits-' + tag, opt)
      st.book = book(waitsExample(NOW))
      await signIn(page)
      await boardReady(page)
      await hideToast(page)
      const ln = lines(page, LINK)
      await ln.evaluate((n) => n.scrollIntoView({ block: 'center', inline: 'center' }))
      const b = await ln.boundingBox()
      assert.ok(b.height < 50, tag + ' 줄 높이 ' + b.height)
      await shot(page, `waits-board-${tag}.png`)
      await noOverflow(page, 'waits-' + tag)
      await card(page, LINK).click()
      await page.locator('#drawer .wt-item').waitFor()
      await page.waitForTimeout(400)
      await shot(page, `waits-detail-${tag}.png`)
      await noOverflow(page, 'waits-detail-' + tag)
      await page.locator('#drawer .close').click()
      await page.locator('[data-view="list"]').first().click()
      const lv = page.locator(`.lv-card[data-key="${LINK}"] > .wt-line`)
      await lv.evaluate((n) => n.scrollIntoView({ block: 'center' }))
      assert.match(await lv.textContent(), /설계 승인을 기다림$/)
      await shot(page, `waits-list-${tag}.png`)
      await ctx.close()
    }
    const snapFile = path.join(tmp, 'snapshot-waits.json'), PV = path.join(tmp, 'preview-waits')
    fs.writeFileSync(snapFile, JSON.stringify(waitsExample(NOW).snapshot))
    execFileSync('node', [buildScript, PV, '--preview', snapFile], { stdio: 'pipe' })
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, locale: 'ko-KR' })
    const page = await ctx.newPage()
    page.on('pageerror', (e) => problems.push(`[preview-waits] pageerror: ${e.message}`))
    await page.clock.install({ time: NOW })
    await page.goto('file://' + path.join(PV, 'index.html'))
    await page.locator('.kb-col').first().waitFor()
    assert.match(await lines(page, LINK).textContent(), /설계 승인을 기다림$/)
    await card(page, LINK).click()
    assert.equal(await page.locator('#drawer [data-unwait]').count(), 0, '미리 보기에서는 보내지 않음')
    await ctx.close()
  })
}
