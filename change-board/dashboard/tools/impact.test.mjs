// (v1.38 change-data-impact-light) 영향 수준 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 지어낸 예시).
//   ONLY='영향 수준' node dashboard/tools/test.mjs --shots <폴더>
import assert from 'node:assert/strict'
import { impactExample, priorExample } from './example.mjs'
import { index, memo, pack } from './atlas.test.mjs'

export async function impactTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  const TRASH = 'notes/add-trash-bin', SYNC = 'notes/offline-sync', LINK = 'notes/share-link-expiry', TAGS = 'notes/tag-colors', KEYS = 'notes/keyboard-shortcuts'
  const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  const start = async (tag, opt, ex = impactExample(NOW), more = {}) => {
    const x = await newPage('impact-' + tag, opt)
    x.st.book = Object.assign(toSheet(ex, { contract: '1.38' }), more)
    await signIn(x.page); await boardReady(x.page); await hideToast(x.page)
    return x
  }
  const open = async (page, key) => { if (await page.locator('#drawer').isVisible()) await page.locator('#drawer .close').click(); await page.locator(`.kc[data-key="${key}"]`).click(); await page.locator('#drawer .detail').waitFor() }
  // 사진: 카드가 보이는 자리로(휴대폰은 구현 중 열로 옆으로 민다)
  const cards = async (page) => { await page.locator(`.kc[data-key="${LINK}"]`).evaluate((n) => n.closest('.kb-col').scrollIntoView({ block: 'start', inline: 'center' })); await page.waitForTimeout(300) }
  const report = async (page, key) => { await open(page, key); await page.locator('#drawer [data-il-open]').click(); await page.locator('#ilBody [data-il-sec]').first().waitFor() }

  await check('(v1.38) 영향 수준 — 카드 맨 윗줄 왼쪽에 이름과 모양 · 예상 · 예상과 다름 · 코드와 다름 · 판정 없음 · 까닭 한 줄', async () => {
    const { ctx, page } = await start('card')
    const sig = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('.kc')].map((n) => { const s = n.querySelector('.kc-top > .il-top'); return [n.dataset.key, s && [s.textContent, s.dataset.il, s === s.parentNode.firstElementChild, s.querySelector('svg path').getAttribute('d')]] })))
    const text = (k) => sig[k] && sig[k][0]
    assert.equal(text(TRASH), '자료 바꿈 +API')
    assert.equal(text(SYNC), '자료 바꿈예상')
    assert.equal(text(LINK), 'API 바꿈예상과 다름')
    assert.equal(text('notes/note-tables'), '더하기예상')
    assert.equal(text('notes/search-index-rebuild'), '코드 안코드와 다름')
    assert.equal(text(KEYS), '화면')
    assert.equal(text(TAGS), '판정 없음')
    assert.equal(text('notes/attachment-size-limit'), '판정 없음')
    assert.equal(sig['notes/dark-theme-tokens'], null) // 빈칸이면 보이지 않는다
    const seen = Object.values(sig).filter(Boolean)
    assert.ok(seen.every((x) => x[2]))
    assert.equal(new Set(seen.map((x) => x[3])).size, 6) // 수준마다 모양이 다르다
    assert.match(await page.locator(`.kc[data-key="${TAGS}"] .il-top`).getAttribute('title'), /판정 없음 — 적은 줄의 꼴이 틀림/)
    // 「판정 없음」은 어느 수준의 색도 아니다(채우지 않은 점선)
    assert.match(await page.locator(`.kc[data-key="${TAGS}"] .il-sig`).evaluate((n) => { const s = getComputedStyle(n); return s.borderTopStyle + ' ' + s.backgroundColor }), /^dashed rgba\(0, 0, 0, 0\)$/)
    assert.match(await page.locator(`.kc[data-key="${LINK}"] .il-why`).textContent(), /^만료된 링크는 노트 대신 410/)
    assert.equal(await page.locator(`.kc[data-key="${LINK}"] .il-why`).evaluate((n) => n.getBoundingClientRect().height < 40), true) // 두 줄까지
    assert.equal(await page.locator(`.kc[data-key="${TAGS}"] .il-why`).count(), 0)
    // 자리 — 영상 썸네일이 있든 없든 카드 안의 같은 곳
    const pos = await page.evaluate(() => [...document.querySelectorAll('.kc .il-top')].map((n) => { const a = n.getBoundingClientRect(), b = n.closest('.kc').getBoundingClientRect(); return [Math.round(a.left - b.left), Math.round(a.top - b.top)].join() }))
    assert.equal(new Set(pos).size, 1, pos.join(' '))
    await cards(page); await shot(page, 'impact-board-1280-light.png')
    await ctx.close()
  })

  await check('(v1.38) 영향 수준 — 칸이 없는 옛 시트 · 깨진 칸이면 아무것도 보이지 않고 나머지는 그대로', async () => {
    const { ctx, page } = await start('old', {}, priorExample(NOW))
    assert.equal(await page.locator('.il-top').count(), 0)
    assert.equal(await page.locator('#levelSelWrap').isVisible(), false)
    assert.equal(await page.locator('#lvSort option[value="impact"]').count(), 0)
    await open(page, LINK)
    assert.equal(await page.locator('.il-box').count(), 0)
    assert.equal(await page.locator('#drawer .pr-box').count(), 1)
    await ctx.close()
    const bad = await newPage('impact-bad'), book = toSheet(impactExample(NOW), { contract: '1.38' })
    book['변경'].slice(1).forEach((r, i) => { r[r.length - 1] = ['data\n{깨짐', 'data', 'x\n[1]', 'x\n{"level":"huge","also":3,"gaps":null}'][i % 4] })
    bad.st.book = book
    await signIn(bad.page); await boardReady(bad.page)
    assert.deepEqual([...new Set(await bad.page.locator('.il-top').allTextContents())], ['판정 없음']) // 모르는 수준은 판정 없음
    await bad.ctx.close()
  })

  await check('(v1.38) 영향 수준 — impact.js 를 내주지 않는 곳에서도 보드가 뜬다', async () => {
    const x = await newPage('impact-nofile', {}, {}, () => { Object.defineProperty(window, 'CB_IMPACT', { get: () => undefined, set: () => {} }) })
    x.st.book = toSheet(impactExample(NOW), { contract: '1.38' })
    await signIn(x.page); await boardReady(x.page)
    await open(x.page, TRASH)
    assert.equal(await x.page.locator('.il-top, .il-box').count(), 0)
    await x.ctx.close()
  })

  await check('(v1.38) 영향 수준 — 거르기(API 가 함께 걸린 것도 API 에) · 필터 풀기 · 목록의 영향 큰 순', async () => {
    const { ctx, page } = await start('filter')
    assert.deepEqual(await page.locator('#levelSel option').allTextContents(), ['모두', '자료 바꿈 (2)', 'API 바꿈 (2)', '더하기 (2)', '코드 안 (1)', '화면 (1)', '판정 없음 (2)'])
    const keys = () => page.locator('.kc').evaluateAll((n) => n.map((x) => x.dataset.key).sort())
    await page.locator('#levelSel').selectOption('data'); assert.deepEqual(await keys(), [TRASH, SYNC])
    await page.locator('#levelSel').selectOption('api'); assert.deepEqual(await keys(), [TRASH, LINK])
    await page.locator('#levelSel').selectOption('none'); assert.deepEqual(await keys(), ['notes/attachment-size-limit', TAGS])
    await page.locator('#clearFilter').click()
    assert.ok((await keys()).length > 8)
    assert.equal(await page.locator('#levelSel').inputValue(), '')
    await page.locator('#viewSeg [data-view="list"]').click()
    await page.locator('#lvSort').selectOption('impact')
    assert.deepEqual((await page.locator('#lvList .lv-card').evaluateAll((n) => n.map((x) => (x.querySelector('.il-top') || { dataset: { il: '-' } }).dataset.il))).slice(0, 10), ['data', 'data', 'api', 'add', 'add', 'code', 'ui', 'none', 'none', '-'])
    assert.equal(await page.locator('#lvList .lv-card').first().getAttribute('data-key'), TRASH) // API 도 걸린 자료 바꿈이 맨 앞
    await shot(page, 'impact-list-1280-light.png')
    await page.reload(); await signIn(page).catch(() => {}); await page.locator('#lvList .lv-card').first().waitFor()
    assert.equal(await page.locator('#lvSort').inputValue(), 'impact') // 고른 정렬은 남는다(있던 규칙)
    await ctx.close()
  })

  await check('(v1.38) 영향 수준 — 자세히의 요약 상자: 켜진 칸 하나 · 예상에서 실제로 · 사람이 고친 것 · 코드와 다름 · 수준이 틀려요', async () => {
    const { ctx, page } = await start('box')
    await open(page, LINK)
    const box = page.locator('#drawer .il-box')
    assert.deepEqual(await box.locator('.il-lamp').evaluateAll((n) => n.map((x) => x.dataset.ilLamp + (x.classList.contains('on') ? '*' : ''))), ['data', 'api*', 'add', 'code', 'ui'])
    assert.match(await box.locator('[data-il-path]').textContent(), /예상 더하기→실제 API 바꿈예상과 다름/)
    assert.equal(await page.evaluate(() => { const a = document.querySelector('#drawer .wt-box'), b = document.querySelector('#drawer .il-box'); return a.nextElementSibling === b }), true) // 기다림 바로 아래
    await page.waitForTimeout(400); await shot(page, 'impact-detail-1280-light.png')
    await box.locator('[data-il-say]').click()
    await page.waitForTimeout(100)
    assert.match(await page.locator('#drawer .acts textarea').inputValue(), /영향 수준 「API 바꿈」 — 그게 아니라 $/)
    await open(page, TRASH)
    assert.equal(await page.locator('#drawer .il-lamp.also').getAttribute('data-il-lamp'), 'api')
    await open(page, 'notes/print-margins')
    assert.match(await page.locator('#drawer [data-il-human]').textContent(), /사람이 고침 코드 안 → 더하기/)
    await open(page, 'notes/search-index-rebuild')
    assert.match(await page.locator('#drawer [data-il-facts]').textContent(), /코드와 다름.*쌓인 행을 고치는 SQL: delete search_index/)
    await page.locator('#drawer .il-box').evaluate((n) => n.scrollIntoView({ block: 'center' })); await page.waitForTimeout(300); await shot(page, 'impact-differs-1280-light.png')
    await page.locator('#drawer [data-il-open]').click()
    assert.match(await page.locator('[data-il-differs]').textContent(), /카드에 적힌 것은 「코드 안」, 보고서가 본 것은 「자료 바꿈」/)
    await page.locator('#ilClose').click()
    await open(page, TAGS)
    assert.match(await page.locator('#drawer .il-sum').textContent(), /판정 없음 — 적은 줄의 꼴이 틀림/)
    assert.equal(await page.locator('#drawer .il-lamp.on').count(), 0)
    await ctx.close()
  })

  await check('(v1.38) 영향 보고서 — 단추를 눌러야 요청: 요청 → 만드는 중 → 보고서 · 두 번 눌러도 한 줄 · 그 뒤 바뀌면 사람이 고름', async () => {
    const x = await start('ask'), { page } = x, req = page.locator('#drawer .il-req'), make = req.locator('[data-il-make]')
    const sent = () => x.st.book['받은 사건'].filter((r) => r[3] === 'impact-report')
    const states = () => req.locator('[data-il-state]').evaluateAll((n) => n.map((y) => y.dataset.ilState))
    await open(page, LINK)
    assert.deepEqual(await states(), ['none'])
    assert.equal(sent().length, 0) // 여는 것만으로는 아무것도 만들지 않는다
    await make.click()
    assert.match(await page.locator('.cf-box').textContent(), /1~3분.*달러쯤/)
    await shot(page, 'impact-ask-1280-light.png')
    await page.locator('.cf-box [data-confirm="cancel"]').click()
    assert.equal(sent().length, 0)
    await make.click(); await page.locator('.cf-box [data-confirm="ok"]').click()
    await req.locator('[data-il-state="sent"]').waitFor()
    assert.equal(await make.count(), 0) // 보낸 뒤에는 단추가 없다
    await page.waitForTimeout(300)
    assert.deepEqual(sent().map((r) => [r[2], r[3], r[4]]), [[LINK, 'impact-report', '']])
    // 수집기가 받은 뒤 — 만드는 중 → 보고서
    const next = async (key, k, doc) => {
      const ex = impactExample(NOW); Object.assign(ex.snapshot.changes.find((c) => c.key === key).impactLevel, k)
      if (doc) ex.docs[key] = (ex.docs[key] || []).concat([{ doc: 'impact-level', body: doc }])
      const b = toSheet(ex, { contract: '1.38' })
      sent().forEach((r) => { r[5] = '2026-12-05T21:00:00+09:00'; r[6] = '보고서 만들기 시작함 — 보통 1~3분' })
      Object.assign(x.st.book, { 변경: b['변경'], 문서: b['문서'] })
      await page.evaluate(() => window.__cb.refresh()); await page.waitForTimeout(400)
    }
    await next(LINK, { request: { state: '만드는 중', at: '2026-12-05 21:01', note: '' } }); await open(page, LINK)
    assert.deepEqual(await states(), ['running']); assert.equal(await make.count(), 0)
    await page.waitForTimeout(400); await shot(page, 'impact-making-1280-light.png')
    await next(LINK, { report: true, reportAt: '2026-12-05 21:03', reportLevel: 'api' }, '# 영향 보고서\n\n```json\n' + JSON.stringify({ v: 2, reportAt: '2026-12-05 21:03', reportLevel: 'api', reportSummary: '410 을 다루지 않는 쪽은 빈 화면이 된다.', items: [{ level: 'api', name: 'GET /shares/{id}', what: '기간이 지나면 410' }] }) + '\n```\n')
    await open(page, LINK)
    assert.deepEqual(await states(), ['report']); assert.equal(await make.count(), 0) // 있는 것은 다시 만들지 않는다
    await req.locator('[data-il-open]').click()
    assert.match(await page.locator('#ilBody .il-sum').textContent(), /^410 을 다루지 않는/)
    await page.locator('#ilClose').click()
    await next(LINK, { report: true, reportAt: '2026-12-05 21:03', reportLevel: 'api', stale: true }); await open(page, LINK)
    assert.match(await req.locator('[data-il-stale]').textContent(), /그 뒤 코드가 바뀜/)
    assert.equal(await make.textContent(), '보고서 다시 만들기'); assert.equal(await req.locator('[data-il-open]').count(), 1)
    await page.waitForTimeout(400); await shot(page, 'impact-stale-1280-light.png')
    // 못 만든 것 · 만드는 중 · 꼴이 틀린 change 에서도 요청은 된다
    await open(page, 'notes/attachment-size-limit')
    assert.deepEqual(await states(), ['failed']); assert.equal(await make.textContent(), '보고서 다시 만들기')
    assert.match(await page.locator('#drawer [data-il-facts]').textContent(), /운영에서 돌리는 SQL 파일 1개/)
    await open(page, 'notes/print-margins'); assert.deepEqual(await states(), ['running'])
    // 글을 시트에 싣지 않는 저장소면 단추 대신 까닭
    await next(TAGS, { closed: true }); await open(page, TAGS)
    assert.deepEqual(await states(), ['closed']); assert.equal(await make.count(), 0)
    await next(TAGS, { closed: false })
    // 수집기가 옛 판이면 단추가 없다
    x.st.book['정보'].find((r) => r[0] === '약속 판')[1] = '1.37'
    await page.evaluate(() => window.__cb.refresh()); await page.waitForTimeout(400)
    await open(page, TAGS); assert.equal(await make.count(), 0)
    await x.ctx.close()
  })

  await check('(v1.38) 영향 수준 보고서 — 전후 · 잰 값과 모름과 예상의 구별 · 부르는 곳 · 못 찾은 범위 · 빈 항목 · 문서 탭에는 없음', async () => {
    const { ctx, page } = await start('report')
    await open(page, TRASH)
    await page.locator('#drawer .tab').first().waitFor()
    assert.equal(await page.locator('#drawer .tab[data-doc="impact-level"]').count(), 0)
    await page.locator('#drawer [data-il-open]').click()
    const body = page.locator('#ilBody'), sec = (id) => body.locator(`[data-il-sec="${id}"]`)
    await sec('items').waitFor()
    assert.deepEqual(await body.locator('[data-il-sec]').evaluateAll((n) => n.map((x) => x.dataset.ilSec)), ['items', 'tables', 'migration', 'amounts', 'time', 'lock', 'rollback', 'irreversible', 'order', 'coexist', 'callers', 'fix', 'others', 'unknown'])
    assert.deepEqual(await sec('items').locator('[data-il-group]').evaluateAll((n) => n.map((x) => x.dataset.ilGroup)), ['data', 'api', 'add'])
    assert.match(await sec('tables').locator('tr[data-op="drop"]').textContent(), /칸 deleted.*boolean not null default false.*없어짐/)
    const notes = body.locator('[data-il-amount="public.notes"]'), att = body.locator('[data-il-amount="public.attachments"]')
    assert.match(await notes.textContent(), /잰 값.*모두184,320건.*바뀌는 것12,480건 \(6\.8%\).*크기256 MB.*하루에 늘어남640\.5건.*에 잼 · 읽기 전용 접속으로 건수를 셈/)
    assert.doesNotMatch(await att.textContent(), /잰 값|\d+건/)
    assert.deepEqual(await att.locator('.il-num b').allTextContents(), ['모름', '모름', '모름', '모름'])
    assert.equal(await body.locator('[data-il-amount="DELETE /notes/{id}"] b').last().textContent(), '모름') // 재지 않은 하루 호출
    assert.match(await body.locator('[data-il-estimate]').textContent(), /^예상/)
    assert.match(await sec('time').locator('h3').textContent(), /예상/)
    assert.equal(await sec('rollback').locator('[data-il-edited]').count(), 1) // 사람이 고친 글
    assert.equal(await body.locator('[data-il-edited]').count(), 1)
    assert.deepEqual(await sec('callers').locator('[data-il-caller] .il-iname .il-tag:last-child').allTextContents(), ['고쳐야 함', '그대로 됨', '모름'])
    assert.match(await sec('callers').textContent(), /찾은 방법등록한 저장소 둘에서.*못 찾은 범위스토어에 올라간 옛 휴대폰 앱/)
    assert.equal(await body.locator('[data-il-table]').count(), 0) // ERD 가 없으면 이름만
    await sec('items').locator('summary').first().click()
    assert.match(await sec('items').locator('pre').first().textContent(), /UPDATE notes SET deleted_at/)
    await sec('items').locator('summary').first().click()
    await shot(page, 'impact-report-1280-light.png')
    await sec('amounts').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(150)
    await shot(page, 'impact-report-amounts-1280-light.png')
    await page.locator('#ilClose').click()
    // 큰 수준의 빈 항목은 「적지 않음」, 진행 중인 change 는 기다림에서
    await report(page, SYNC)
    for (const id of ['rollback', 'order', 'time']) assert.match(await sec(id).textContent(), /적지 않음/)
    assert.deepEqual(await body.locator('[data-il-amount="public.notes"] .il-num b').allTextContents(), ['모름', '모름', '모름', '모름'])
    assert.match(await sec('others').textContent(), /이 작업을 기다림/)
    await sec('others').locator('[data-il-go]').first().click()
    await page.locator(`#drawer .detail:not([data-key="${SYNC}"])`).waitFor()
    assert.equal(await page.locator('#impactDialog').isVisible(), false)
    // 낮은 수준은 있는 것만 짧게
    await report(page, KEYS)
    assert.deepEqual(await body.locator('[data-il-sec]').evaluateAll((n) => n.map((x) => x.dataset.ilSec)), ['items'])
    await ctx.close()
  })

  await check('(v1.38) 영향 수준 보고서 — 테이블 이름에서 아키텍처 ERD 로 · 다시 잰 양은 문서를 다시 읽어 보인다 · 나눠 읽지 못하면 글만', async () => {
    const swap = (v) => (v === 'memo' ? 'notes' : v === '아키텍처 memo' ? '아키텍처 notes' : v)
    const ex = impactExample(NOW)
    const x = await start('atlas', {}, ex, { 아키텍처: index(NOW).filter((r) => r[0] !== 'till').map((r) => r.map(swap)), '아키텍처 notes': pack(memo()) })
    await report(x.page, TRASH)
    await x.page.locator('#ilClose').click()
    // 바뀐 때는 그대로인데 양만 다시 잰 경우
    const next = impactExample(NOW), c = next.snapshot.changes.find((y) => y.key === TRASH), d = next.docs[TRASH].find((y) => y.doc === 'impact-level')
    const old = c.impactLevel.measured
    c.impactLevel.measured = '2026-12-05 23:59'
    d.body = d.body.replaceAll(old, '2026-12-05 23:59').replace('184320', '190000')
    Object.assign(x.st.book, { 변경: toSheet(next, { contract: '1.38' })['변경'], 문서: toSheet(next, { contract: '1.38' })['문서'] })
    await x.page.evaluate(() => window.__cb.refresh()); await x.page.waitForTimeout(400)
    await report(x.page, TRASH)
    assert.match(await x.page.locator('[data-il-amount="public.notes"]').textContent(), /190,000건/)
    await x.page.locator('[data-il-table="public.notes"]').click()
    await x.page.locator('#atBody [data-at-head]', { hasText: 'notes' }).first().waitFor()
    assert.equal(await x.page.locator('#drawer').isVisible(), false)
    assert.match(x.page.url(), /space=atlas/)
    await x.ctx.close()
    const cut = impactExample(NOW), cd = cut.docs[TRASH].find((y) => y.doc === 'impact-level')
    cd.body = cd.body.slice(0, 900) + '…(잘림)'
    const y = await start('cut', {}, cut)
    await open(y.page, TRASH); await y.page.locator('#drawer [data-il-open]').click()
    await y.page.locator('#ilBody .md').waitFor()
    assert.match(await y.page.locator('#ilBody').textContent(), /나눠 읽지 못해 글만/)
    assert.doesNotMatch(await y.page.locator('#ilBody').textContent(), /"items"/)
    await y.ctx.close()
  })

  await check('(v1.38) 영향 수준 — 승인 · Accept 확인 창의 한 줄 · 막지 않는다', async () => {
    const { ctx, page } = await start('confirm')
    await open(page, TRASH)
    await page.locator('#drawer [data-act="accept"]').click()
    assert.match(await page.locator('.cf-box [data-il-confirm="data"]').textContent(), /^영향 수준: 자료 바꿈 \+API — 지움 표시가/)
    assert.equal(await page.locator('.cf-box [data-confirm="ok"]').isEnabled(), true)
    await shot(page, 'impact-accept-1280-light.png')
    await page.locator('.cf-box [data-confirm="cancel"]').click()
    await open(page, 'notes/print-margins')
    await page.locator('#drawer [data-appr-act="approve"], #drawer .appr-list button', { hasText: '승인' }).first().click()
    assert.match(await page.locator('.cf-box [data-il-confirm="add"]').textContent(), /^영향 수준: 더하기\(예상\) — 여백 값이/)
    await page.locator('.cf-box [data-confirm="cancel"]').click()
    await page.evaluate((k) => { const c = window.__cb.state.changes.find((x) => x.key === k); const n = window.__cb.impact.confirmLine(c); document.body.appendChild(n); n.id = 'probe' }, TAGS)
    assert.equal(await page.locator('#probe').textContent(), '영향 수준: 판정 없음')
    await ctx.close()
  })

  await check('(v1.38) 영향 수준 보고서 — 키보드로 열고 닫기: ESC 는 보고서만 · 초점이 단추로 돌아감 · 뒤로 가기도 보고서만', async () => {
    const { ctx, page } = await start('keys')
    await open(page, TRASH)
    const btn = page.locator('#drawer [data-il-open]')
    await btn.focus(); await page.keyboard.press('Enter')
    await page.locator('#ilBody [data-il-sec]').first().waitFor()
    assert.equal(await page.evaluate(() => document.activeElement.id), 'ilClose')
    await page.keyboard.press('Escape'); await page.waitForTimeout(150)
    assert.equal(await page.locator('#impactDialog').isVisible(), false)
    assert.equal(await page.locator('#drawer').isVisible(), true)
    assert.equal(await page.evaluate(() => document.activeElement.hasAttribute('data-il-open')), true)
    await page.keyboard.press('Enter'); await page.locator('#impactDialog').waitFor()
    await page.evaluate(() => history.back()); await page.locator('#impactDialog').waitFor({ state: 'hidden' })
    assert.equal(await page.locator('#drawer').isVisible(), true)
    await page.keyboard.press('Escape')
    assert.equal(await page.locator('#drawer').isVisible(), false)
    await ctx.close()
  })

  await check('(v1.38) 영향 수준 — 1280 어둡게 · 390 밝게 · 어둡게: 넘침 없음 · 글자 대비 4.5', async () => {
    for (const [tag, opt] of [['1280-light', {}], ['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...PHONE, colorScheme: 'light' }], ['390-dark', { ...PHONE, colorScheme: 'dark' }]]) {
      const { ctx, page } = await start(tag, opt)
      const contrast = () => page.evaluate(() => {
        const rgb = (s) => s.match(/[\d.]+/g).map(Number), lum = (c) => c.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0)
        const bg = (n) => { for (; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor); if (c.length < 4 || c[3] > 0) return c } return [255, 255, 255] }
        return [...document.querySelectorAll('.il-sig, .il-note, .il-why, .il-line, .il-lamp, .il-tag, .il-faint, .il-none, .il-num span, .il-sum')].filter((n) => n.getClientRects().length).map((n) => { const a = lum(rgb(getComputedStyle(n).color)), b = lum(bg(n)); return [n.className + ' ' + n.textContent, (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)] }).filter((x) => x[1] < 4.5)
      })
      assert.deepEqual(await contrast(), [], tag)
      await noOverflow(page, 'impact-board-' + tag)
      if (tag !== '1280-light') { await cards(page); await shot(page, `impact-board-${tag}.png`) }
      await open(page, TRASH)
      await page.locator('#drawer .il-box').evaluate((n) => n.scrollIntoView({ block: 'center' })); await page.waitForTimeout(300)
      if (tag !== '1280-light') await shot(page, `impact-detail-${tag}.png`)
      await page.locator('#drawer [data-il-open]').click(); await page.locator('#ilBody [data-il-sec]').first().waitFor()
      const over = await page.evaluate(() => { const b = document.getElementById('ilBody'), d = document.getElementById('impactDialog').getBoundingClientRect(); return [b.scrollWidth - b.clientWidth, d.left < 0 || d.right > innerWidth + 0.5, [...b.querySelectorAll('*')].filter((n) => n.getClientRects().length && n.getBoundingClientRect().right > d.right + 0.5).length] })
      assert.deepEqual(over, [0, false, 0], tag)
      if (tag.startsWith('390')) assert.deepEqual(await page.evaluate(() => { const r = document.getElementById('impactDialog').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)] }), [390, 844])
      await noOverflow(page, 'impact-report-' + tag)
      assert.deepEqual(await contrast(), [], 'report ' + tag)
      if (tag !== '1280-light') await shot(page, `impact-report-${tag}.png`)
      await page.locator('[data-il-sec="amounts"]').evaluate((n) => n.scrollIntoView()); await page.waitForTimeout(150)
      if (tag !== '1280-light') await shot(page, `impact-report-amounts-${tag}.png`)
      await ctx.close()
    }
  })
}
