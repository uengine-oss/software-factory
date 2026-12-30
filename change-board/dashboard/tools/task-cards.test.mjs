// (Q-1229-06) 단순 작업 카드(보드 · 목록) — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='단순 작업 카드' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
import assert from 'node:assert/strict'

export async function taskCardTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW } = h
  const ago = (min) => kstIso(NOW - min * 60000), DAY = 1440
  const row = (id, min, status, text, o = {}) => [id, ago(min), o.source || '채팅', o.cls || '단순 작업', text, o.interpret || '', status, o.answer ? '예' : '아니오', o.answer || '', o.done ? ago(o.done) : '',
    o.related || '', o.follow || '', o.ack ? ago(o.ack) : '', o.change || '', o.ask || '']
  const NEW = 'Q-1205-10', WORK = 'Q-1205-11', DONE = 'Q-1205-12', FAIL = 'Q-1205-13', ACK = 'Q-1205-14'
  const book = (extra = []) => {
    const b = toSheet(example(NOW)), head = b['질문'][0], keep = b['질문'].slice(1).filter((r) => r[3] !== '단순 작업')
    b['질문'] = [head,
      row(NEW, 3, '접수', '보드의 글자 크기를 조금 키워 주세요.'),
      row(WORK, 20, '답하는 중', '「질문」 탭에서 진행 중인 것을 위로 올려 주세요.', { interpret: '탭의 차례를 바꾸고 묶음 제목을 붙인다', ask: 'A-1205-02' }),
      row(DONE, 90, '답함', '요약 칸의 숫자를 누르면 목록이 열리게 해 주세요.', { interpret: '요약 칸 → 목록 연결', answer: '**요약 칸**을 누르면 그 단계의 목록이 열려요.\n\n- 휴대폰에서도 같아요.', done: 10, related: '커밋 https://github.com/example-org/board/commit/5b7856e' }),
      row(FAIL, 200, '못 함', '지난달 기록을 한 파일로 내려받게 해 주세요.', { answer: '기록이 30일만 남아 있어 지난달 것을 만들 수 없어요.', done: 30 }),
      row(ACK, 3 * DAY, '확인함', '메뉴 이름을 「요청」으로 바꿔 주세요.', { answer: '바꿨어요.', done: 3 * DAY - 60, ack: 2 * DAY }),
      row('Q-1101-01', 34 * DAY, '확인함', '한 달이 넘은 일', { answer: '했어요.', done: 34 * DAY, ack: 33 * DAY }),
      row('Q-1204-20', DAY, 'change 로 옮김', '노트를 표로 보게 해 주세요.', { change: 'notes/note-tables' }),
      ...extra, ...keep]
    return b
  }
  const inCol = (page, id) => page.locator(`.tk-card[data-tk-id="${id}"]`).evaluateAll((n) => n.map((x) => x.closest('.kb-col').dataset.stage))
  const card = (page, id) => page.locator(`.tk-card[data-tk-id="${id}"]`)
  const act = (page, id, kind) => page.locator(`[data-tk-row="${id}"] [data-tk-act="${kind}"]`)
  const flow = (page, id, want) => page.waitForFunction(([k, w]) => { const n = document.querySelector(`.kb-li[data-flow-key="${k}"] > .flow`); return (n ? n.getAttribute('data-flow') : '') === w }, [id, want])
  const openAt = async (name, o, b) => { const r = await newPage(name, o, { book: b }); await signIn(r.page); await boardReady(r.page); return r }

  await check('단순 작업 카드 — 상태마다 제 열(접수 · 구현 중 · 검수 대기 · 종료) · 30일 넘은 것 · change 로 옮긴 것 · 질문은 없음 · 열 개수에는 세고 change 통계에는 안 셈 · 표시와 화면 이름', async () => {
    const plain = toSheet(example(NOW)); plain['질문'] = plain['질문'].filter((r) => r[3] !== '단순 작업')
    const before = await openAt('tk-none', {}, plain)
    const kpis = (page) => page.$$eval('.kpi', (n) => n.map((x) => [x.dataset.kpi, x.querySelector('.kpi-value').textContent]))
    const counts = (page) => page.$$eval('.kb-col', (n) => Object.fromEntries(n.map((x) => [x.dataset.stage, +x.querySelector('.kb-count').textContent])))
    const k0 = await kpis(before.page), c0 = await counts(before.page)
    await before.ctx.close()
    const { ctx, page } = await openAt('tk-cols', {}, book())
    assert.deepEqual(await Promise.all([NEW, WORK, DONE, FAIL, ACK].map((id) => inCol(page, id))), [['접수'], ['구현 중'], ['검수 대기'], ['검수 대기'], ['종료']])
    assert.equal(await page.locator('.tk-card').count(), 5)
    const c1 = await counts(page)
    assert.deepEqual(['접수', '구현 중', '검수 대기', '종료'].map((s) => c1[s] - c0[s]), [1, 1, 2, 1])
    assert.deepEqual(await kpis(page), k0, 'change 통계는 그대로')
    assert.match(await card(page, WORK).textContent(), /Q-1205-11[\s\S]*탭의 차례를 바꾸고[\s\S]*단순 작업작업 중/)
    assert.match(await card(page, DONE).textContent(), /결과 — 요약 칸을 누르면[\s\S]*단순 작업다 됨/)
    assert.match(await card(page, FAIL).textContent(), /이유 — 기록이 30일만[\s\S]*못 함/)
    assert.deepEqual(await page.$$eval('[data-tk-row]', (n) => n.map((x) => [x.dataset.tkRow, ...[...x.querySelectorAll('button')].map((b) => b.textContent)])), [[DONE, '확인함', '다시 요청'], [FAIL, '확인함', '다시 요청']])
    assert.equal(await page.locator(`.kb-li[data-flow-key="${WORK}"] .ask-bell.wait`).getAttribute('data-ask-ids'), 'A-1205-02')
    await hideToast(page)
    await card(page, DONE).scrollIntoViewIfNeeded()
    await shot(page, 'task-cards-1280-light.png')
    // 자세히
    await card(page, WORK).click()
    const d = page.locator('#drawer')
    await d.locator('.tk-detail .ask[data-ask="A-1205-02"]').waitFor()
    assert.match(await d.textContent(), /단순 작업 · Q-1205-11[\s\S]*작업자가 이해한 내용/)
    assert.match(page.url(), /open=Q-1205-11/)
    await shot(page, 'task-detail-work-1280-light.png')
    await page.keyboard.press('Escape')
    await card(page, DONE).click()
    assert.match(await d.locator('.tk-detail').textContent(), /결과요약 칸을 누르면/)
    assert.equal(await d.locator('[data-act], .fb-box').count(), 0, 'Accept · 반려는 없다')
    assert.deepEqual(await d.locator('[data-qa-act]').allTextContents(), ['확인함', '다시 요청', 'change 로 바꾸기'])
    await shot(page, 'task-detail-done-1280-light.png')
    await page.keyboard.press('Escape')
    // 목록 — 칩 · 펼침 · 찾기
    await page.locator('[data-view="list"]').first().click()
    await page.locator('#lvChips [data-stage="검수 대기"]').click()
    assert.equal(await page.locator('#lvList .lv-card').count(), c1['검수 대기'])
    await page.locator(`.lv-card[data-tk-id="${FAIL}"] .lv-toggle`).click()
    assert.match(await page.locator(`.lv-card[data-tk-id="${FAIL}"] .tk-detail`).textContent(), /못 한 이유기록이 30일만/)
    await shot(page, 'task-list-1280-light.png')
    await ctx.close()
  })

  await check('단순 작업 카드 — 카드에서 바로 확인함(qa-ack) · 다시 요청(qa-followup, 글 필수) · 처리 중 테두리 · 확인하면 「종료」로 · 이어받은 것도 「종료」 · 거절되면 까닭', async () => {
    const { ctx, page, st } = await openAt('tk-act', {}, book())
    await act(page, DONE, 'qa-ack').click()
    await flow(page, DONE, 'wait')
    assert.deepEqual(st.appends[0].body.values[0].slice(2), [DONE, 'qa-ack', ''])
    assert.equal(await page.locator(`[data-tk-row="${DONE}"]`).count(), 0, '처리하는 동안은 단추를 거둔다')
    assert.ok(!(await page.locator('#drawer .tk-detail').count()), '자세히는 열리지 않는다')
    await act(page, FAIL, 'qa-followup').click()
    const ok = page.locator('.cf-box [data-confirm="ok"]')
    assert.ok(await ok.isDisabled())
    await page.locator('.cf-box textarea').fill('남아 있는 30일만이라도 내려받게 해 주세요.')
    await hideToast(page)
    await shot(page, 'task-again-1280-light.png')
    await ok.click()
    await flow(page, FAIL, 'wait')
    assert.deepEqual(st.appends[1].body.values[0].slice(2), [FAIL, 'qa-followup', '남아 있는 30일만이라도 내려받게 해 주세요.'])
    // 수집기: 확인함 · 다시 요청을 받고 새 번호
    const ev = st.book['받은 사건'], q = st.book['질문']
    ev.at(-2)[5] = ev.at(-1)[5] = kstIso(NOW + 30000); ev.at(-2)[6] = '확인함'; ev.at(-1)[6] = '받음'
    Object.assign(q.find((r) => r[0] === DONE), { 6: '확인함', 12: kstIso(NOW + 30000) })
    q.splice(1, 0, [ 'Q-1205-15', kstIso(NOW + 40000), '대시보드', '단순 작업', '남아 있는 30일만이라도 내려받게 해 주세요.', '', '접수', '아니오', '', '', '', FAIL, '', '', ''])
    await page.clock.fastForward(61000)
    await page.locator(`.kb-col[data-stage="접수"] .tk-card[data-tk-id="Q-1205-15"]`).waitFor()
    assert.deepEqual([await inCol(page, DONE), await inCol(page, FAIL)], [['종료'], ['종료']])
    assert.match(await card(page, FAIL).textContent(), /이어서 Q-1205-15로 다시 요청했어요/)
    await ctx.close()
    // 거절된 확인함
    const b = book(); b['받은 사건'].push([ago(1), 'tester@example.com', FAIL, 'qa-ack', '', ago(0.5), '거절: 아직 답하지 않음(못 함)'])
    const bad = await openAt('tk-bad', {}, b)
    assert.match(await bad.page.locator(`[data-tk-row="${FAIL}"] .bad`).textContent(), /확인함 — 받지 않았어요\. 거절/)
    await bad.ctx.close()
  })

  await check('단순 작업 카드 — 새 요청이 이어질 때 늘 한 장: 요청 카드만 → (줄만 읽힘) 옮기는 중 → 단순 작업 카드만 · 열어 둔 자세히도 이어짐', async () => {
    const b = book(), ev = b['받은 사건'], at = kstIso(NOW - 60000), ASK = '달력에 공휴일을 표시해 주세요.', ID = 'Q-1205-16'
    ev.push([at, 'tester@example.com', 'auto', 'propose', 'review=none\n\n' + ASK, ago(0.5), '접수 — change 를 만드는 중'])
    const id = 'row:' + ev.length, line = ev.length - 1
    const { ctx, page, st } = await openAt('tk-link', {}, b)
    const both = () => page.evaluate((t) => [...document.querySelectorAll('.kb-col .kc')].filter((n) => n.querySelector('.kc-title').textContent === t).map((n) => n.dataset.rq || n.dataset.tk), ASK)
    assert.deepEqual(await both(), ['received'])
    await page.locator(`.kc[data-rq-id="${id}"]`).click()
    // 질문 탭에 먼저 오름(이어진 줄은 아직) → 요청 카드만
    const add = () => st.book['질문'].splice(1, 0, [ID, kstIso(NOW), '대시보드', '단순 작업', ASK, '', '접수', '아니오', '', '', '', '', '', '', ''])
    add()
    await page.clock.fastForward(21000)
    await page.waitForTimeout(400)
    assert.deepEqual(await both(), ['received'])
    // 이어진 줄만 읽힘 → 옮기는 중
    st.book['질문'].splice(1, 1)
    st.book['받은 사건'][line][6] = '단순 작업 ' + ID + ' 으로 접수'
    await page.clock.fastForward(61000)
    await page.waitForFunction((k) => document.querySelector(`.kc[data-rq-id="${k}"]`)?.dataset.rq === 'moving', id)
    assert.deepEqual(await both(), ['moving'])
    add()
    await page.clock.fastForward(61000)
    await card(page, ID).waitFor()
    assert.deepEqual(await both(), ['접수'])
    assert.equal(await page.locator('#drawer .tk-detail').getAttribute('data-tk-detail'), ID)
    await ctx.close()
  })

  await check('단순 작업 카드 — 「질문 · 단순 작업」 탭: 진행 중(새것부터) 위, 확인할 것 아래 · 묶음 제목 · 단순 작업의 화면 이름', async () => {
    const { ctx, page } = await openAt('tk-tab', {}, book())
    await page.locator('#spTab-qa').click()
    assert.deepEqual(await page.$$eval('#qaList > li', (n) => n.map((x) => x.dataset.qa || x.textContent)), ['진행 중 3', 'Q-1205-04', NEW, WORK, '확인할 것 3', 'Q-1205-02', DONE, FAIL])
    assert.deepEqual(await page.$$eval('#qaList [data-qa-status]', (n) => n.map((x) => x.textContent)), ['접수', '접수', '작업 중', '답함', '다 됨', '못 함'])
    await shot(page, 'task-tab-1280-light.png', true)
    await ctx.close()
  })

  for (const scheme of ['light', 'dark']) {
    await check('단순 작업 카드 — 휴대폰 390 ' + scheme + ': 단추 44px · 넘치지 않음', async () => {
      const { ctx, page } = await openAt('tk-phone-' + scheme, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme }, book())
      if (await page.locator('#lvList .lv-card').count()) await page.locator('[data-view="board"]').first().tap()
      await hideToast(page)
      await card(page, DONE).scrollIntoViewIfNeeded()
      for (const b of await page.locator(`[data-tk-row="${DONE}"] button`).all()) assert.ok((await b.boundingBox()).height >= 44)
      await noOverflow(page, 'task-' + scheme)
      await shot(page, `task-cards-390-${scheme}.png`)
      await card(page, DONE).tap()
      await page.locator('#drawer .tk-detail').waitFor()
      await noOverflow(page, 'task-detail-' + scheme)
      await shot(page, `task-detail-390-${scheme}.png`)
      await ctx.close()
    })
  }
}
