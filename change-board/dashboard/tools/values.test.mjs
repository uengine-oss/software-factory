// (v1.32 · 2026-12-26 business-value-score) 비즈니스 가치 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='가치' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 카드의 BV · 자세히(항목 점수 · 근거 · 비슷한 지난 작업 · 없음 표시) · PO 고치기(값 7개뿐 · 받은 사건 한 줄 · 처리 중 · 결과) · 역할 · 옛 수집기 · 보드에서 빠진 change 고치기 ·
// 통계 맨 앞(이번 주 · 지난주 대비 · 주별 · 누적 · 월별 · 저장소 · 구성 · AI/PO · 참여자) · 합 = 사람 합 + 모름 · 거르기 · 1280/390 밝게/어둡게 · 미리 보기.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { valuesExample } from './example.mjs'

const LINK = 'notes/share-link-expiry', LINKS = 'notes/share-links', KEYS = 'notes/keyboard-shortcuts', TABLE = 'notes/note-tables', MARGIN = 'notes/print-margins', LOGIN = 'notes/login-timeout'
export async function valuesTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp, buildScript } = h
  let made = null
  const example = () => { made = made || JSON.stringify(valuesExample(NOW)); return JSON.parse(made) }
  const book = (ex, contract = '1.32') => toSheet(ex, { contract })
  const card = (page, key) => page.locator(`.kc[data-key="${key}"]`)
  const box = (page) => page.locator('#drawer .va-box')
  const num = async (loc) => Number((await loc.textContent()).replace(/[^\d.]/g, ''))
  const start = async (tag, opt, ex = example(), contract) => { const p = await newPage(tag, opt); p.st.book = book(ex, contract); await signIn(p.page); await boardReady(p.page); await hideToast(p.page); return p }
  const toStats = async (page) => { await page.locator('#statsViewBtn').click(); await page.locator('#vaCard').waitFor() }

  await check('(v1.32) 비즈니스 가치 — 카드의 BV · 자세히의 항목 점수 · 근거 · 비슷한 지난 작업 견주기 · 비슷한 것 없음 · 기다림 · 못 함', async () => {
    const { ctx, page } = await start('va-card')
    assert.equal(await card(page, LINK).locator('.va-pill').textContent(), 'BV 26AI 확인 전')
    assert.equal(await card(page, LINKS).locator('.va-pill').textContent(), 'BV 29PO 확정')
    assert.match(await card(page, LINKS).locator('.va-pill').getAttribute('title'), /BV\) 29 = 사용자 13 \+ 시간 8 \+ 리스크 8 · PO 확정/)
    assert.equal(await card(page, TABLE).locator('.va-pill').count(), 0, '점수가 없으면 표시 없음')
    await card(page, LINK).evaluate((n) => n.scrollIntoView({ block: 'center' }))
    await shot(page, 'value-board-1280.png')
    await card(page, LINK).click()
    const b = box(page)
    assert.equal(await b.locator('[data-va-bv]').textContent(), '26')
    assert.deepEqual(await b.locator('[data-va-score]').allTextContents(), ['8', '5', '13'])
    assert.match(await b.locator('.va-items').textContent(), /오래된 링크로 자료가 새는 일을 막음/)
    // 비슷한 지난 작업 셋 — 항목 점수 · 누가 정했는지 · 높고 낮은 까닭
    const rows = b.locator('[data-va-refrow]')
    assert.equal(await rows.count(), 3)
    assert.equal(await rows.nth(1).locator('td').first().textContent(), '밤마다 백업 확인 PO 확정')
    assert.deepEqual(await rows.nth(1).locator('td.num').allTextContents(), ['3', '5', '21', '29'])
    assert.match(await b.locator('.va-refwhy').nth(1).textContent(), /한 칸 낮게 봄$/)
    assert.deepEqual(await b.locator('.va-me td.num').allTextContents(), ['8', '5', '13', '26'])
    await b.evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' }))
    await page.waitForTimeout(350)
    await shot(page, 'value-detail-1280.png')
    const open = async (key) => { await page.evaluate((k) => window.__cb.open(k), key); await page.locator(`#drawer .va-box[data-va-box="${key}"]`).waitFor() }
    await open(KEYS)
    assert.match(await b.locator('[data-va-noref]').textContent(), /비슷한 지난 작업이 없어, 고정 기준 예시/)
    await open(TABLE)
    assert.match(await b.locator('[data-va-empty]').textContent(), /매기는 중/)
    await open(MARGIN)
    assert.match(await b.locator('[data-va-empty]').textContent(), /매기지 못했어요 — 모델 응답 시간이 지남\. PO 가 직접/)
    // PO 가 확정한 것: AI 의견이 다르면 함께 · 이력 앞뒤 점수
    await open(LINKS)
    assert.match(await b.locator('.va-by').textContent(), /^하윤 님이 확정 · /)
    assert.deepEqual(await b.locator('.va-aiop').allTextContents(), ['AI 의견 5 · '])
    await b.locator('.va-log summary').click()
    assert.deepEqual(await b.locator('.va-log li').evaluateAll((n) => n.map((x) => x.textContent.replace(/^\S+ \S+ /, ''))), ['하윤 13 · 5 · 8 (BV 26) → 13 · 8 · 8 (BV 29)', 'AI 점수 없음 → 13 · 5 · 8 (BV 26)'])
    await ctx.close()
  })

  await check('(v1.34) 재작업 · 오류 수정은 약 절반 — 까닭 · 앞 작업 · 새 몫 · 옛 기능 · 새 일에는 없음 · PO 가 정하면 AI 의견으로', async () => {
    const FIX = 'notes/attachment-size-limit', OLD = 'book/onboarding-guide'
    const ex = example()
    ex.values.rows.find((r) => r[0] === LINK)[16] = `${FIX} · 8,8,5 · AI · 비슷한 불편\nnotes/crash-on-paste · 8,8,5 · AI · 급한 정도가 같음`
    const { ctx, page, st } = await start('va-rework', {}, ex)
    const b = box(page)
    const open = async (key) => { await page.evaluate((k) => window.__cb.open(k), key); await page.locator(`#drawer .va-box[data-va-box="${key}"]`).waitFor() }
    await open(FIX)
    const root = ex.values.rows.find((r) => r[0] === 'notes/crash-on-paste')[10], bv = await num(b.locator('[data-va-bv]'))
    assert.equal(root, 21)
    const goal = root / 2 + 6
    assert.ok(bv >= goal * 0.9 && bv <= goal + 0.5, '절반 + 새 몫 6 = ' + bv)
    const t = await b.locator('[data-va-rework]').textContent()
    assert.match(t, new RegExp(`재작업 · 오류 수정BV 21 → ${bv}앞 작업을 고치거나 다시 하는 일이라 고치는 몫은 원래 값 21의 약 절반`))
    assert.match(t, /새로 더한 기능의 몫 6은 낮추지 않고 더했어요 — 첨부를 올리기 전에/)
    assert.equal(await b.locator('[data-va-rework] [data-va-ref="notes/crash-on-paste"]').count(), 1)
    assert.match(await b.locator('.va-me').textContent(), /낮추기 전\) 88521$/)
    assert.match(await card(page, FIX).locator('.va-pill').getAttribute('title'), /PO 확인 전 · 고치는 일이라 21에서 낮춤/)
    await b.evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' }))
    await page.waitForTimeout(350)
    await shot(page, 'value-rework-1280.png')
    await open(OLD)
    assert.equal(await num(b.locator('[data-va-bv]')), 6)
    assert.match(await b.locator('[data-va-rework="-"]').textContent(), /BV 12 → 6이미 있는 기능을 고치거나/)
    await open(LINK)
    assert.equal(await b.locator('[data-va-rework]').count(), 0)
    assert.match(await b.locator(`[data-va-refrow="${FIX}"]`).textContent(), /\(낮추기 전\)/, '모델이 본 점수임을 적는다')
    assert.doesNotMatch(await b.locator('[data-va-refrow="notes/crash-on-paste"]').textContent(), /낮추기 전/)
    // 먼저 한 고침들이 원래 값을 다 쓴 것 · 예외 · PO 확정
    const row = ex.values.rows.find((r) => r[0] === FIX), show = async (cell, re) => { row[20] = cell; st.book = book(ex); await page.clock.runFor(61000); await page.waitForFunction((x) => new RegExp(x).test(document.querySelector('#drawer [data-va-rework]').textContent), re.source) }
    await open(FIX)
    await show('고침 · notes/crash-on-paste · 21 · 21\n낮추기 전 · 8,8,5', /나눠 써서 가장 낮은 점수로/)
    await show('고침 · notes/crash-on-paste · 21 · 0\n낮추기 전 · 8,8,5\n예외 · 아무도 들어오지 못함', /낮추지 않았어요 — 아무도 들어오지 못함앞 작업: 붙여 넣으면 멈춤/)
    row[11] = 'PO 확정'; row[12] = '하윤'
    await show('고침 · 옛 기능\n낮추기 전 · 8,8,5', /AI 의견: 이미 있는 기능/)
    await ctx.close()
  })

  await check('(v1.34) AI 가 매긴 점수는 황색 · PO 가 정한 점수는 녹색 — 카드 · 목록 · 자세히 · 통계 · 글자로도 · 글자 대비 4.5 이상(밝게 · 어둡게)', async () => {
    const rgb = (loc, prop) => loc.evaluate((n, p) => getComputedStyle(n)[p].match(/[\d.]+/g).slice(0, 3).map(Number), prop)
    const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }); return 0.2126 * r + 0.7152 * g + 0.0722 * b }
    const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }
    const hue = ([r, g, b]) => { const mx = Math.max(r, g, b), d = mx - Math.min(r, g, b); return (mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4) * 60 }
    for (const scheme of ['light', 'dark']) {
      const { ctx, page } = await start('va-color-' + scheme, { colorScheme: scheme })
      const look = async (loc, side) => {
        const bg = await rgb(loc, 'backgroundColor'), fg = await rgb(loc, 'color'), c = ratio(bg, fg)
        assert.ok(c >= 4.5, `${scheme} ${side} 대비 ${c.toFixed(2)}`)
        const h = hue(fg); assert.ok(side === 'PO' ? h > 100 && h < 160 : h > 30 && h < 60, `${scheme} ${side} 색상 ${h}`)
        assert.match(await loc.textContent(), side === 'PO' ? /PO 확정$/ : /AI 확인 전$/)
      }
      await look(card(page, LINK).locator('.va-pill'), 'AI'); await look(card(page, LINKS).locator('.va-pill'), 'PO')
      await page.locator('[data-view="list"]').first().click()
      await look(page.locator(`.lv-card[data-key="${LINK}"] .va-pill`), 'AI'); await look(page.locator(`.lv-card[data-key="${LINKS}"] .va-pill`), 'PO')
      await page.evaluate((k) => window.__cb.open(k), LINK); await look(box(page).locator('.va-top .va-tag'), 'AI')
      await page.evaluate((k) => window.__cb.open(k), LINKS); await look(box(page).locator('.va-top .is-po'), 'PO')
      await page.locator('#drawer .close').click()
      await toStats(page)
      await page.locator('[data-va-tile="done"]').click()
      await look(page.locator('#vaList .va-tag:not(.is-po)').first(), 'AI'); await look(page.locator('#vaList .va-tag.is-po').first(), 'PO')
      const paper = await rgb(page.locator('#vaCard'), 'backgroundColor')
      for (const [cls, lo, hi] of [['.va-by-ai', 30, 60], ['.va-by-po', 100, 160]]) {
        const c = await rgb(page.locator('#vaSide ' + cls), 'backgroundColor')
        assert.ok(hue(c) > lo && hue(c) < hi && ratio(c, paper) >= 3, scheme + cls)
      }
      await page.locator('#vaSide').evaluate((n) => n.scrollIntoView({ block: 'center' }))
      await shot(page, `value-side-1280-${scheme}.png`)
      await ctx.close()
    }
  })

  await check('(v1.32) 비즈니스 가치 — PO 고치기: 고를 수 있는 값 일곱 · 받은 사건 value 한 줄 · 처리 중 → PO 확정 · 거절 글', async () => {
    const ex = example()
    const { ctx, page, st } = await start('va-edit', {}, ex)
    await card(page, LINK).click()
    const b = box(page)
    await b.locator('[data-va-open]').click()
    assert.deepEqual(await b.locator('.va-fib').first().locator('button').allTextContents(), ['1', '2', '3', '5', '8', '13', '21'])
    assert.equal(await b.locator('.va-edit input, .va-edit textarea').count(), 0, '다른 수를 넣을 자리가 없음')
    assert.deepEqual(await b.locator('[aria-checked="true"]').allTextContents(), ['8', '5', '13'], '지금 점수에서 시작')
    await b.locator('[data-va-pick="user=13"]').click()
    await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowRight') // 자판
    assert.equal(await b.locator('[data-va-sum]').textContent(), '31')
    // 1분 읽기로 화면이 다시 그려져도 고르던 것은 그대로
    ex.values.rows.find((r) => r[0] === LINKS)[2] += ' '
    st.book = book(ex)
    await page.clock.runFor(61000)
    assert.deepEqual(await b.locator('[aria-checked="true"]').allTextContents(), ['13', '5', '13'])
    await b.locator('.va-edit').evaluate((n) => n.scrollIntoView({ block: 'center' }))
    await shot(page, 'value-edit-1280.png')
    const n = st.appends.length
    await b.locator('[data-va-save]').click()
    await b.locator('[data-va-busy]').waitFor()
    await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .va-box').textContent))
    assert.equal(st.appends.length, n + 1)
    assert.deepEqual(st.appends[n].body.values[0].slice(2), [LINK, 'value', 'user=13 time=5 risk=13'])
    assert.match(await b.locator('[data-va-busy]').textContent(), /사용자 13 · 시간 5 · 리스크 13/)
    assert.equal(await b.locator('[data-va-open]').count(), 0, '처리되기 전에는 다시 보내지 않음')
    // 수집기가 처리한 시트
    const r = ex.values.rows.find((x) => x[0] === LINK)
    r[7] = 13; r[10] = 31; r[11] = 'PO 확정'; r[12] = '하윤'
    const evs = st.book['받은 사건']
    st.book = book(ex); st.book['받은 사건'] = evs
    const last = evs[evs.length - 1]; last[5] = kstIso(NOW + 90000); last[6] = 'BV 31(PO 확정) — 8,5,13 → 13,5,13'
    await page.clock.runFor(61000)
    await b.locator('.va-top .is-po').waitFor()
    assert.equal(await b.locator('[data-va-bv]').textContent(), '31')
    assert.equal(await card(page, LINK).locator('.va-pill').textContent(), 'BV 31PO 확정')
    assert.match(await page.locator('#drawer .ev-list [data-ev-kind="value"]').textContent(), /가치 점수.*BV 31\(PO 확정\).*사용자 13 · 시간 5 · 리스크 13/)
    last[6] = '거절: 역할 없음(po)'
    await page.clock.runFor(61000)
    await b.locator('.act-msg.bad').waitFor()
    assert.match(await b.locator('.act-msg.bad').textContent(), /거절: 역할 없음\(po\)/)
    await ctx.close()
  })

  await check('(v1.32) 비즈니스 가치 — PO 가 아니면 · 옛 수집기면 고치기 없음(점수는 보임) · 탭이 없는 옛 시트는 예전 그대로 · 꼴이 틀린 점수는 버림', async () => {
    for (const [tag, contract, poOff, re] of [['old', '1.31', false, /약속 1\.32/], ['role', '1.32', true, /역할이 있어야/]]) {
      const ex = example()
      if (poOff) ex.roles = [['tester@example.com', '하윤', false, true, false]]
      const { ctx, page } = await start('va-' + tag, {}, ex, contract)
      await card(page, LINK).click()
      await page.waitForFunction((src) => new RegExp(src).test(document.querySelector('#drawer .va-box').textContent), re.source)
      assert.equal(await box(page).locator('[data-va-bv]').textContent(), '26')
      assert.equal(await box(page).locator('[data-va-open]').count(), 0, tag)
      await ctx.close()
    }
    const ex = example()
    ex.values.rows.find((r) => r[0] === LINK)[7] = 4
    const { ctx, page, st } = await start('va-notab', {}, ex)
    assert.equal(await card(page, LINK).locator('.va-pill').count(), 0, '피보나치가 아닌 점수는 쓰지 않음')
    delete st.book['가치']
    await page.reload(); await boardReady(page)
    assert.equal(await page.locator('.va-pill').count(), 0)
    await card(page, LINK).click()
    await page.locator('#drawer .detail').waitFor()
    assert.equal(await box(page).count(), 0)
    await page.locator('#drawer .close').click()
    await page.locator('#statsViewBtn').click()
    await page.locator('#stSum').waitFor()
    assert.equal(await page.locator('#vaCard').isVisible(), false)
    await ctx.close()
  })

  await check('(v1.32) 가치 창출 통계 — 맨 앞 · 이번 주 · 지난주 대비 · 누적 · 예정 · 버림 제외 · 사람 합 + 모름 = 누적 · 거르기 · 목록에서 보드 밖 change 고치기', async () => {
    const ex = example()
    const { ctx, page, st } = await start('va-stats', {}, ex)
    await toStats(page)
    assert.equal(await page.locator('#statsView > :not(.vh)').first().getAttribute('id'), 'vaCard', '통계의 맨 앞')
    // 시트 줄에서 따로 센 값과 같은지
    const rows = ex.values.rows.map((r) => ({ key: r[0], stage: r[3], end: Date.parse(r[6] || ''), s: r.slice(7, 10), bv: r[10], side: r[11], ppl: r[17].split('\n').filter(Boolean).length })).filter((r) => r.bv !== '')
    const done = rows.filter((r) => r.stage === '종료'), sum = (l) => l.reduce((a, r) => a + r.bv, 0), D = 86400000
    const w0 = Date.parse('2026-11-30T00:00:00+09:00'), wk = done.filter((r) => r.end >= w0), lw = done.filter((r) => r.end >= w0 - 7 * D && r.end < w0), same = lw.filter((r) => r.end <= NOW - 7 * D)
    const tile = (i) => page.locator('#vaKpi .va-tile').nth(i)
    const total = sum(done)
    assert.ok(rows.some((r) => r.stage === '버림'), '예시에 점수가 있는 버림이 있음')
    assert.equal(await num(tile(0).locator('.va-tv')), sum(wk))
    const diff = sum(wk) - sum(same)
    assert.equal(await tile(1).locator('.va-tv').textContent(), '+' + diff)
    assert.equal(await tile(1).locator('.va-ts').textContent(), `지난주 같은 때까지 ${sum(same)} · 지난주 전체 ${sum(lw)}`)
    assert.ok(sum(lw) > sum(same), '지난주 토요일 밤 · 일요일 것은 비교에서 빠짐')
    assert.equal(await num(tile(2).locator('.va-tv')), total)
    assert.equal(await num(tile(3).locator('.va-tv')), sum(rows.filter((r) => !['종료', '버림'].includes(r.stage))))
    // 배분: 반올림 전 합 = 누적, 화면의 합 글도 같음
    const o = await page.evaluate(() => { const v = window.__cb.state.vaSum; return { people: v.people, total: v.total, last: v.weeks[v.weeks.length - 1].sum, items: v.items, sides: v.sides, repos: v.repos, months: v.months } })
    const add = (m) => Object.values(m).reduce((a, x) => a + (x.bv == null ? x : x.bv), 0)
    assert.ok(Math.abs(add(o.people) - total) < 1e-9)
    assert.equal(o.people['참여자 모름'].bv, sum(done.filter((r) => !r.ppl)))
    assert.ok(o.people['참여자 모름'].bv > 0)
    assert.deepEqual(Object.keys(o.people).sort(), ['도현', '민서', '참여자 모름', '하윤'], '채팅 · AI · 알 수 없음은 사람이 아님')
    for (const m of [o.items, o.sides, o.repos, o.months]) assert.equal(add(m), total)
    assert.equal(o.last, total, '누적 곡선의 끝')
    assert.equal(await page.locator('#vaPeopleSum').textContent(), `모두 더하면 ${total} = 누적 창출 가치`)
    assert.equal(await page.locator('#vaPeople .hbar').last().getAttribute('data-name'), '참여자 모름')
    // 하윤 · 민서 둘이 한 change 는 반씩
    assert.deepEqual(await page.evaluate(() => window.__cb.values.share(window.__cb.values.get('notes/image-paste'))), { 하윤: 6.5, 민서: 6.5 })
    assert.match(await page.locator('#vaCard .vs-rule').textContent(), /BV = 지연 비용.*작업 크기로 나누지 않아요/)
    assert.match(await page.locator('#vaNone').textContent().catch(() => ''), /^$|점수가 없는/)
    await page.locator('#vaCard').scrollIntoViewIfNeeded()
    await shot(page, 'value-stats-1280.png')
    await page.locator('#vaCard').screenshot({ path: path.join(tmp, 'x.png') })
    // 풍선
    await page.locator('#vaWeek [data-va-band]').last().hover()
    assert.match(await page.locator('#vaWeek .tp-tip').textContent(), new RegExp('11/30 ~ 12/6' + sum(wk) + ' 창출한 가치끝난 change ' + wk.length + '건'))
    await page.locator('#vaCurve .tp-hit').focus()
    await page.keyboard.press('ArrowLeft')
    assert.match(await page.locator('#vaCurve .tp-tip').textContent(), new RegExp('까지' + (total - sum(wk)) + ' 누적 가치'))
    // 막대 → 목록 · 보드에 있으면 자세히, 빠졌으면 그 자리에서
    await page.locator('#vaWeek [data-va-band]').last().click()
    assert.equal(await page.locator('#vaList [data-va-item]').count(), wk.length)
    await page.locator('[data-va-tile="done"]').click()
    const more = page.locator('[data-va-more]'); if (await more.count()) await more.click()
    assert.equal(await page.locator('#vaList [data-va-item]').count(), done.length)
    const off = page.locator(`details[data-va-item="${LOGIN}"]`)
    await off.locator('summary').first().click()
    await off.locator('[data-va-open]').click()
    await off.locator('[data-va-pick="time=21"]').click()
    await off.evaluate((n) => n.scrollIntoView({ block: 'center' }))
    await shot(page, 'value-list-1280.png')
    const n = st.appends.length
    await off.locator('[data-va-save]').click()
    await off.locator('[data-va-busy]').waitFor()
    await page.waitForFunction(() => window.__cb.state.actMsg['notes/login-timeout'])
    assert.deepEqual(st.appends[n].body.values[0].slice(2), [LOGIN, 'value', 'user=13 time=21 risk=13'])
    await page.locator('[data-va-close]').click()
    assert.equal(await page.locator('#vaList').isVisible(), false)
    // 저장소 거르기
    await page.locator('#repoSel').selectOption('book')
    assert.equal(await num(tile(2).locator('.va-tv')), sum(done.filter((r) => r.key.startsWith('book/'))))
    assert.match(await page.locator('#vaSub').textContent(), /저장소 book 만/)
    await page.locator('#repoSel').selectOption('')
    await page.locator('#query').fill('공유 링크')
    await page.waitForFunction(() => /찾기 「공유 링크」 만/.test(document.querySelector('#vaSub').textContent))
    assert.equal(await num(tile(2).locator('.va-tv')), sum(done.filter((r) => ['notes/share-links', 'notes/tp-share-expiry-fix'].includes(r.key))))
    assert.equal(await page.locator('#vaNone').isVisible(), false, '빠진 건수도 같은 거르기로')
    await ctx.close()
  })

  await check('(v1.32) 가치 창출 통계 — 점수가 하나도 없을 때 · 한 주뿐일 때 · 끝난 때를 모르는 것 · 점수 없는 끝난 change 수', async () => {
    const ex = example()
    ex.values.rows = ex.values.rows.filter((r) => r[0] === LINK)
    const { ctx, page, st } = await start('va-empty', {}, ex)
    await toStats(page)
    assert.equal(await num(page.locator('[data-va-tile="done"] .va-tv')), 0)
    const ended = ex.snapshot.stats.filter((e) => e.stage === '종료').length
    assert.match(await page.locator('#vaNone').textContent(), new RegExp('끝난 change ' + ended + '건'))
    await noOverflow(page, 'value-empty')
    const full = example(), one = full.values.rows.find((r) => r[0] === 'notes/quick-search'), und = full.values.rows.find((r) => r[0] === 'notes/word-count')
    und[6] = ''
    full.values.rows = [one, und]
    st.book = book(full)
    await page.reload(); await page.locator('#vaCard').waitFor() // (보던 보기를 기억함)
    assert.equal(await num(page.locator('[data-va-tile="done"] .va-tv')), one[10] + und[10], '끝난 때를 몰라도 누적에는 듦')
    assert.equal(await page.evaluate(() => window.__cb.state.vaSum.week.bv), one[10])
    assert.equal(await page.evaluate(() => window.__cb.state.vaSum.weeks.at(-1).sum), one[10] + und[10])
    await ctx.close()
  })

  await check('(v1.32) 비즈니스 가치 — 1280 어둡게 · 휴대폰 390 밝게 · 어둡게 · 목록 보기 · 스냅숏 미리 보기', async () => {
    const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', { ...phone, colorScheme: 'light' }], ['390-dark', { ...phone, colorScheme: 'dark' }]]) {
      const { ctx, page } = await start('va-' + tag, opt)
      await card(page, LINK).evaluate((n) => n.click())
      const b = box(page)
      await b.locator('[data-va-open]').evaluate((n) => n.click())
      await b.evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' }))
      await page.waitForTimeout(400)
      await shot(page, `value-detail-${tag}.png`)
      await page.evaluate(() => window.__cb.open('notes/attachment-size-limit'))
      await b.locator('[data-va-rework]').evaluate((n) => n.scrollIntoView({ block: 'center' }))
      await page.waitForTimeout(300)
      await shot(page, `value-rework-${tag}.png`)
      await noOverflow(page, 'value-rework-' + tag)
      await page.evaluate((k) => window.__cb.open(k), LINK)
      await b.locator('[data-va-fib], .va-edit').first().waitFor()
      await b.locator('.va-edit').evaluate((n) => n.scrollIntoView({ block: 'center' }))
      await shot(page, `value-edit-${tag}.png`)
      await noOverflow(page, 'value-detail-' + tag)
      const over = await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth)
      assert.ok(over <= 0, tag + ' 서랍 가로 넘침 ' + over)
      await page.locator('#drawer .close').click()
      await page.locator('[data-view="list"]').first().click()
      assert.equal(await page.locator(`.lv-card[data-key="${LINK}"] .va-pill`).textContent(), 'BV 26AI 확인 전')
      await toStats(page)
      await page.locator('[data-va-tile="done"]').click()
      await page.locator('#vaCard').evaluate((n) => n.scrollIntoView({ block: 'start' }))
      await shot(page, `value-stats-${tag}.png`)
      await shot(page, `value-stats-${tag}-full.png`, true)
      await noOverflow(page, 'value-stats-' + tag)
      await ctx.close()
    }
    const snapFile = path.join(tmp, 'snapshot-values.json'), PV = path.join(tmp, 'preview-values')
    fs.writeFileSync(snapFile, JSON.stringify(example().snapshot))
    execFileSync('node', [buildScript, PV, '--preview', snapFile], { stdio: 'pipe' })
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, locale: 'ko-KR' })
    const page = await ctx.newPage()
    page.on('pageerror', (e) => problems.push(`[preview-values] pageerror: ${e.message}`))
    await page.clock.install({ time: NOW })
    await page.goto('file://' + path.join(PV, 'index.html'))
    await page.locator('.kb-col').first().waitFor()
    assert.equal(await card(page, LINK).locator('.va-pill').textContent(), 'BV 26AI 확인 전')
    await card(page, LINK).click()
    assert.equal(await page.locator('#drawer [data-va-open]').count(), 0, '미리 보기에서는 보내지 않음')
    await ctx.close()
  })
}
