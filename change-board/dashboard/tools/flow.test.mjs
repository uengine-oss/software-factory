// (2026-12-28) 처리 중 테두리 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='테두리' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 보내는 중 → 접수 기다림 → 진행 → 끝 · 전송 실패 · 실패 · 사람이 풀 기다림 · 다른 사람의 사건 · 새로 고침 · 끝을 정한 때(수집 끊김 · 접수 안 됨) ·
// 승인 요청 · 질문에 답한 카드와 그 change · 목록 · 자세히 · 카드 크기 그대로 · 움직임 줄이기 · 1280/390 밝게/어둡게.
import assert from 'node:assert/strict'

export async function flowTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW } = h
  const TRASH = 'notes/add-trash-bin'
  const li = (page, key) => page.locator(`.kb-li:has(> .kc[data-key="${key}"])`)
  const state = async (page, key) => { const f = li(page, key).locator(':scope > .flow'); return await f.count() ? f.getAttribute('data-flow') : '' }
  const until = (page, key, want) => page.waitForFunction(([k, w]) => { const n = document.querySelector(`.kb-li:has(> .kc[data-key="${k}"]) > .flow`); return (n ? n.getAttribute('data-flow') : '') === w }, [key, want])
  const book = () => { // 예시에 있던 처리 전 사건은 걷고 시작한다
    const b = toSheet(example(NOW))
    b['받은 사건'] = b['받은 사건'].filter((r, i) => !i || r[5] || r[6])
    return b
  }
  const ev = (key, kind, min, result = '', who = 'other@example.com', text = '') => [kstIso(NOW - min * 60000), who, key, kind, text, result ? kstIso(NOW) : '', result]
  const action = (b, key, result) => { b['변경'].find((r) => r[0] === key)[22] = result ? 'accept: ' + result : '' }
  const collected = (b, t) => { b['정보'].find((r) => r[0] === '마지막 수집 시각')[1] = kstIso(t) }

  await check('처리 중 테두리 — 누르면 보내는 중 → 접수 기다림 → 진행 → 끝, 카드 크기는 그대로 · 전송이 실패하면 바로 멈춤', async () => {
    const { ctx, page, st } = await newPage('flow', {}, { book: book() })
    await signIn(page)
    await boardReady(page)
    assert.equal(await state(page, TRASH), '')
    await page.locator(`.kc[data-key="${TRASH}"]`).click()
    // 시트에 덧붙이기를 붙잡아 「보내는 중」을 본다
    let go
    const held = new Promise((r) => { go = r })
    await ctx.route(/:append/, async (r) => { await held; await r.fallback() })
    await page.locator('#drawer [data-act="accept"]').click()
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await until(page, TRASH, 'send')
    assert.equal(await page.locator('#drawer .drawer > .flow').getAttribute('data-flow'), 'send', '자세히도 같은 규칙')
    assert.equal(await li(page, TRASH).locator('.flow').getAttribute('aria-label'), '보내는 중')
    go()
    await until(page, TRASH, 'wait')
    const row = st.book['받은 사건'].at(-1)
    const step = async (result) => { row[5] = kstIso(NOW + 30000); row[6] = result; action(st.book, TRASH, result); collected(st.book, await page.evaluate(() => Date.now())); await page.clock.fastForward(61000) }
    await step('진행 중 — archive 커밋 7c7c7c7 푸시 · CI 기다림')
    await until(page, TRASH, 'run')
    // 테두리는 자리를 차지하지 않는다
    const same = await li(page, TRASH).evaluate((n) => { const f = n.querySelector(':scope > .flow'), a = n.getBoundingClientRect(); f.remove(); n.classList.remove('flowing'); const b = n.getBoundingClientRect(); return [a.width - b.width, a.height - b.height] })
    assert.deepEqual(same, [0, 0])
    await step('진행 중 — 검수 끝 · 충돌 — main 합치기 기다림 — 풀리면 이어서 병합')
    await until(page, TRASH, '')
    await step('진행 중 — 병합 실패가 풀림(7c7c7c7) · 확인부터 다시')
    await until(page, TRASH, 'run')
    await step('병합됨 9f8e7d6 · archive openspec/changes/archive/2026-12-05-add-trash-bin')
    await until(page, TRASH, '')
    assert.equal(await page.locator('#drawer .drawer > .flow').count(), 0)
    // 전송 실패 → 곧바로 멈추고 기존 오류
    st.write403 = true
    await page.locator('#drawer [data-act="feedback"]').click()
    await page.locator('#drawer .fb-box textarea').fill('다시 봐 주세요')
    await page.locator('#drawer [data-fb-send]').click()
    await page.locator('#drawer .act-msg.bad').waitFor()
    assert.equal(await state(page, TRASH), '')
    await ctx.close()
  })

  await check('처리 중 테두리 — 다른 사람이 누른 것 · 새로 고침 · 실패 · 사람이 풀 기다림 · 끝을 정한 때', async () => {
    const b = book()
    const keys = b['변경'].slice(1).map((r) => r[0])
    const [k1, k2, k3, k4, k5, k6] = keys.filter((k) => k !== TRASH)
    for (const k of keys) action(b, k, '')
    b['받은 사건'] = [b['받은 사건'][0], ev(k1, 'feedback', 1), ev(k2, 'accept', 40, '진행 중 — CI 기다림(7c7c7c7)'), ev(k3, 'accept', 2, '실패: CI 시간 초과(60분)'),
      ev(k4, 'accept', 2, '진행 중 — 검수 끝 · CI 실패 — 고치기 기다림 — 풀리면 이어서 병합'), ev(k5, 'hold', 16), ev(k6, 'accept', 3, '실패: PR 이 초안'), ev(k6, 'accept', 1)]
    const { ctx, page, st } = await newPage('flow-others', {}, { book: b })
    await signIn(page)
    await boardReady(page)
    const all = async () => { const o = []; for (const k of [k1, k2, k3, k4, k5, k6]) o.push(await state(page, k)); return o }
    assert.deepEqual(await all(), ['wait', 'run', '', '', '', 'wait'], '피드백 · 진행 · 실패 · CI 고치기 기다림 · 16분째 접수 안 됨 · 다시 보낸 Accept')
    await page.reload()
    await boardReady(page)
    assert.deepEqual(await all(), ['wait', 'run', '', '', '', 'wait'])
    // 수집이 끊기면(같은 자료만 읽힘) 15분 뒤에는 모두 멈춘다 — 카드마다 타이머 없이
    st.gets = 0
    await page.clock.runFor(16 * 60000)
    await page.waitForFunction(() => !document.querySelector('.flow'))
    await ctx.close()
  })

  await check('처리 중 테두리 — 승인 요청의 답 · 질문의 확인함은 그 카드와 이어진 change 카드에, 목록 보기에도', async () => {
    const b = book()
    const ask = b['승인 요청'].find((r) => r[0] === 'A-1205-03'), askKey = ask[3]
    b['받은 사건'].push(ev(ask[0], 'answer', 1, '', 'tester@example.com', 'decision=approve'))
    const { ctx, page } = await newPage('flow-asks', {}, { book: b })
    await signIn(page)
    await boardReady(page)
    assert.equal(await state(page, askKey), 'wait')
    assert.equal(await page.locator(`#asksView .q-card[data-ask="${ask[0]}"] > .flow`).count(), 1)
    await page.locator('#spTab-qa').click()
    const q = page.locator('#qaList .q-card.qa:has([data-qa-act="qa-ack"])').first()
    const id = await q.getAttribute('data-qa')
    await q.locator('[data-qa-act="qa-ack"]').click()
    await page.locator(`#qaList .q-card.qa[data-qa="${id}"] > .flow[data-flow="wait"]`).waitFor()
    await hideToast(page)
    await shot(page, 'flow-qa-1280-light.png')
    await page.goto('https://www.example.com/factory/?view=list')
    await page.locator(`.lv-card[data-key="${askKey}"] > .flow`).waitFor()
    await ctx.close()
  })

  await check('처리 중 테두리 — 1280 · 390 밝게 · 어둡게, 움직임 줄이기면 멈춘 점선', async () => {
    for (const [scheme, width, reduce, tag] of [['light', 1280, false, '1280-light'], ['dark', 1280, false, '1280-dark'], ['light', 390, false, '390-light'], ['dark', 390, true, '390-dark-reduced']]) {
      const b = book()
      b['받은 사건'].push(ev(TRASH, 'feedback', 1), ev('notes/dark-theme-tokens', 'marketing', 1))
      const { ctx, page } = await newPage('flow-' + tag, { colorScheme: scheme, viewport: { width, height: 860 }, reducedMotion: reduce ? 'reduce' : 'no-preference' }, { book: b })
      await signIn(page)
      await until(page, TRASH, 'wait')
      await hideToast(page)
      assert.equal(await li(page, TRASH).locator('.flow-dash').evaluate((n) => getComputedStyle(n).animationName), reduce ? 'none' : 'flow')
      assert.match(await li(page, TRASH).locator('.flow-dash').evaluate((n) => getComputedStyle(n).strokeDasharray), /10/)
      await li(page, TRASH).evaluate((n) => n.scrollIntoView({ block: 'center', inline: 'center' }))
      await shot(page, `flow-board-${tag}.png`)
      await noOverflow(page, 'flow-' + tag)
      await page.locator(`.kc[data-key="${TRASH}"]`).click()
      await page.locator('#drawer .drawer > .flow').waitFor()
      await page.clock.runFor(400)
      await shot(page, `flow-detail-${tag}.png`)
      await ctx.close()
    }
  })
}
