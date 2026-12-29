// (v1.43 · 2026-12-29 effort-estimate-ui-first) 예상 시간 · 모델과 생각 깊이 · 화면 시안 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='예상 시간' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 카드의 예상 범위 · 자세히(예상 · 실제 · 근거 · 추천과 고른 값 · 쓴 것) · PO 바꾸기(받은 사건 한 줄) · 새 요청의 고르기(첫 줄 낱말 · 고르지 않으면 옛 꼴 그대로) ·
// 화면 시안 사진이 든 물음 · 통계(틀린 정도 · 점 · 요인 · 뺀 요인 · 기록) · 자료 적음 · 옛 수집기 · 1280/390 밝게/어둡게.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { questionsExample, valuesExample } from './example.mjs'

const SYNC = 'notes/offline-sync', KEYS = 'notes/keyboard-shortcuts', LINK = 'notes/share-link-expiry', DONE = 'notes/dark-theme-tokens', Q = 'A-1205-11'
const PIC = (t, c) => `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420"><rect width="640" height="420" fill="#f4f5f7"/><rect width="640" height="52" fill="${c}"/><text x="24" y="34" font-family="sans-serif" font-size="20" fill="#fff">${t}</text>${[0, 1, 2, 3].map((i) => `<rect x="24" y="${80 + i * 78}" width="592" height="62" rx="10" fill="#fff" stroke="#d8dbe0"/><rect x="44" y="${102 + i * 78}" width="${300 - i * 40}" height="14" rx="7" fill="#aeb4bd"/>`).join('')}</svg>`
const F = (size, more) => Object.assign({ size, ui: false, browser: false, app: false, data: false, outside: false, unknown: false, docs: false, langs: ['javascript'] }, more)
export function effortExample(now, few) {
  const ex = questionsExample(now), v = valuesExample(now), at = (m) => new Date(now - m * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const act = (min, wait) => ({ min, wait, start: at(min + wait + 60), end: at(60), model: 'claude-opus-5-5', effort: 'high', ok: true })
  for (const k of ['stats', 'reviewers', 'throughput', 'values']) { if (v[k]) ex[k] = v[k]; if (v.snapshot[k]) ex.snapshot[k] = v.snapshot[k] }
  const ask = ex.asks.find((r) => (Array.isArray(r) ? r[0] : r.id) === Q), o = (name, pros, cons, recommended) => ({ name, pros, cons, ...(recommended ? { recommended: true } : {}) })
  ask[5] = '화면 시안을 봐 주세요 — 맞춘 글을 보이는 자리'
  ask[6] = '지어낸 자료로 움직이는 화면이에요. 볼 것은 두 가지예요.\n\n- 맞춘 글이 있다는 표시가 눈에 잘 띄는지\n- 휴대폰에서 두 글을 견주기 쉬운지\n\n기다리는 동안 저장하는 부분을 이어서 만들어요.'
  ask[18] = JSON.stringify({ v: 1, choices: [{ q: '이 화면으로 이어 갈까요', options: [o('이대로 이어 간다', '바로 나머지를 만들어요', '뒤에 고치면 일이 늘어요', true), o('고칠 것이 있다', '지금 고치면 가장 싸요', '화면을 고치는 만큼 늦어져요')] }], defaultAt: JSON.parse(ask[18]).defaultAt })
  const changes = {
    [SYNC]: { run: { show: { work: 41 * 60, why: '답', since: at(20) } }, facts: F(4, { ui: true, browser: true, data: true, outside: true }), advice: { model: 'opus', effort: 'high', why: '저장과 화면이 함께 바뀌고 두 기기의 글을 합쳐야 해서' }, pick: { effort: 'xhigh', by: '하윤', at: at(50) },
      similar: [{ key: 'notes/past-81', why: '저장하는 꼴과 화면을 함께 바꾼 것이 같음' }, { key: 'notes/past-67', why: '브라우저 시험의 양이 비슷함' }],
      mock: { ask: Q, at: at(20), pics: [{ id: 'mockpicture01', name: 'PC 화면.png' }, { id: 'mockpicture02', name: '휴대폰 390.png' }] } },
    [KEYS]: { run: { show: { from: at(12) } }, facts: F(2, { ui: true }), advice: { model: 'sonnet', effort: 'medium', why: '한 화면 안에서 끝나고 할 일이 분명해서' }, similar: [{ key: 'notes/past-75', why: '한 화면만 고친 일' }] },
    [LINK]: { facts: F(3, { browser: true }), advice: { model: 'opus', effort: 'high', why: '권한을 다루어 놓치면 자료가 새서' }, similar: [], actual: act(74, 190) },
    [DONE]: { facts: F(2, { ui: true }), advice: { model: 'sonnet', effort: 'medium', why: '색만 바꿔서' }, actual: act(200, 5) },
  }
  ex.effort = JSON.parse(execFileSync('python3', [new URL('./effort-example.py', import.meta.url).pathname], { input: JSON.stringify({ now: now / 1000, stats: ex.snapshot.stats, changes, few: !!few }), maxBuffer: 1 << 24 }).toString())
  ex.snapshot.effort = ex.effort.effort.list
  ex.snapshot.effortFit = ex.effort.fit.list
  return ex
}

export async function effortTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  let made = null
  const example = () => { made = made || JSON.stringify(effortExample(NOW)); return JSON.parse(made) }
  const start = async (tag, opt, ex = example(), contract = '1.44', sheetOpt = {}) => {
    const p = await newPage('effort-' + tag, opt)
    await p.ctx.route(/^https:\/\/drive\.google\.com\/thumbnail\?/, (r) => r.fulfill({ status: 200, contentType: 'image/svg+xml', body: PIC(r.request().url().includes('01') ? 'PC' : '390', '#2a78d6') }))
    p.st.book = toSheet(ex, { contract, ...sheetOpt })
    await signIn(p.page); await boardReady(p.page); await hideToast(p.page)
    return { ...p, sent: () => p.st.appends.map((a) => a.body.values[0].slice(2)) }
  }
  const pill = (page, key) => page.locator(`.kc[data-key="${key}"] .ef-pill`)
  const open = async (page, key) => { await page.evaluate((k) => window.__cb.open(k), key); await page.locator(`#drawer .ef-box[data-ef-box="${key}"]`).waitFor(); await page.waitForTimeout(300) }
  const box = (page) => page.locator('#drawer .ef-box')
  const toStats = async (page) => { await page.locator('#statsViewBtn').click(); await page.locator('#efCard').waitFor(); await page.locator('#efCard').evaluate((n) => n.scrollIntoView({ block: 'start' })) }

  await check('(v1.43) 예상 시간 — 카드의 범위 · 자세히의 근거 · 추천과 사람이 고른 값 · 실제로 쓴 것 · 예상과 실제', async () => {
    const { ctx, page } = await start('card')
    assert.equal(await pill(page, LINK).count(), 0, '검수 대기 · 끝난 것에는 예상을 보이지 않음')
    await open(page, SYNC)
    const b = box(page)
    assert.match(await b.locator('[data-ef-est]').textContent(), /^.+ ~ .+$/, '전체 범위는 자세히에 그대로')
    assert.equal(await b.locator('[data-ef-sim]').count(), 2)
    assert.deepEqual(await b.locator('[data-ef-from]').allTextContents(), ['AI 추천', '사람이 고름'])
    assert.match(await b.textContent(), /AI 추천은 높음/)
    assert.equal(await b.locator('[data-ef-mock]').textContent(), '먼저 보기')
    assert.equal(await b.locator('.ef-pic').count(), 2)
    await b.evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' }))
    await shot(page, 'effort-detail-1280.png')
    await open(page, LINK)
    assert.equal(await b.locator('[data-ef-real]').textContent(), '1시간 14분')
    assert.match(await b.textContent(), /답을 기다린 시간 3시간 10분/)
    assert.equal(await b.locator('[data-ef-used]').textContent(), 'Opus · 높음 (claude-opus-5-5)')
    await open(page, DONE)
    assert.match(await b.textContent(), /예상보다 오래 걸림/)
    assert.equal(await b.locator('[data-ef-open]').count(), 0, '끝난 일은 바꾸지 않음')
    await ctx.close()
  })

  // (v1.44 · effort-remaining-ring) 남은 시간과 링 — cells = {key: [예상, 일한 시간]}, 예상은 가운데 60분(20 ~ 100)
  const at = (m, s = 0) => new Date(NOW - m * 60000 - s * 1000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const withCells = (cells) => {
    const ex = example(), H = ex.effort.effort.header
    for (const r of ex.effort.effort.rows) if (cells[r[0]]) { r[H.indexOf('예상')] = cells[r[0]][0] || '20 · 60 · 100 · 식 · 90 · ' + at(60); r[H.indexOf('일한 시간')] = cells[r[0]][1] }
    return ex
  }
  const say = (page, key) => pill(page, key).locator('[data-ef-say]').textContent()
  const ringOf = (n) => n.locator('.ef-ring').evaluate((g) => ({ name: g.getAttribute('aria-label'), dash: g.querySelector('.ef-ra').getAttribute('stroke-dasharray'), bars: getComputedStyle(g.querySelector('.ef-rp')).display !== 'none', mark: getComputedStyle(g.querySelector('.ef-rx')).display !== 'none', shown: getComputedStyle(g).display !== 'none' }))

  await check('(v1.44) 남은 시간 — 새로 고치지 않아도 걸린 시간은 늘고 남은 시간은 줄며, 링이 그만큼 비고, 다 쓰면 「넘김」으로 바뀐다', async () => {
    const { ctx, page } = await start('left', undefined, withCells({ [KEYS]: ['', '가는 중 · ' + at(28)], [SYNC]: ['', '가는 중 · ' + at(57)] }))
    assert.equal(await say(page, KEYS), '28분 걸림 · 약 32분 남음')
    assert.equal(await say(page, SYNC), '57분 걸림 · 약 3분 남음')
    assert.deepEqual(await ringOf(pill(page, KEYS)), { name: '예상 시간의 53% 남음', dash: '53.3 100', bars: false, mark: false, shown: true })
    await pill(page, KEYS).evaluate((n) => { n.__same = true })
    await page.clock.fastForward(5 * 60000)
    assert.equal(await say(page, KEYS), '33분 걸림 · 약 27분 남음')
    assert.equal(await say(page, SYNC), '1시간 2분 걸림 · 2분 넘김')
    assert.ok(await pill(page, KEYS).evaluate((n) => n.__same), '카드를 다시 그리지 않고 글과 링만')
    await open(page, KEYS)
    const now = box(page).locator('.ef-now')
    assert.equal(await now.locator('[data-ef-say]').textContent(), '33분 걸림 · 약 27분 남음')
    assert.match(await now.textContent(), /AI가 일한 시간만 넣었어요/)
    assert.equal(await page.locator('.ef-ring').evaluateAll((l) => l.filter((n) => n.closest('[aria-live]:not([aria-live=off]), [role=status]')).length), 0, '화면 읽기 프로그램에 매분 알리지 않는다')
    await ctx.close()
  })

  await check('(v1.44) 남은 시간 — 넘김 · 답 기다림 · 보류 · 앞 작업 · 조용함은 글과 모양이 다르고, 멈춘 것은 시간이 가도 그대로', async () => {
    const cases = [
      ['가는 중 · ' + at(72), '1시간 12분 걸림 · 12분 넘김', false, true], ['멈춤 · 1680 · 답 · ' + at(300), '답 기다림 · 28분 걸림 · 약 32분 남음', true, false],
      ['멈춤 · 4320 · 보류 · ' + at(300), '보류 중 · 1시간 12분 걸림 · 12분 넘김', true, false], ['멈춤 · 0 · 앞 작업 · ' + at(300), '앞 작업을 기다림 · 0분 걸림 · 약 1시간 남음', true, false],
      ['멈춤 · 1680 · 조용 · ' + at(40), '30분 넘게 멈춤 · 28분 걸림 · 약 32분 남음', true, false], ['멈춤 · 1680 · 처음 보는 까닭 · ' + at(40), '멈춤 · 28분 걸림 · 약 32분 남음', true, false],
      ['가는 중 · ' + at(60), '1시간 걸림 · 예상만큼 씀', false, false], ['가는 중 · ' + at(61), '1시간 1분 걸림 · 1분 넘김', false, true], ['가는 중 · ' + at(59, 30), '59분 걸림 · 약 1분 남음', false, false], ['가는 중 · ' + at(-3), '0분 걸림 · 약 1시간 남음', false, false]]
    for (const [i, [cell, want, bars, mark]] of cases.entries()) {
      const { ctx, page } = await start('left-' + i, undefined, withCells({ [KEYS]: ['', cell] }))
      assert.equal(await say(page, KEYS), want)
      const g = await ringOf(pill(page, KEYS))
      assert.deepEqual([g.bars, g.mark, g.shown], [bars, mark, true], want)
      assert.match(g.name, bars ? /^멈춤, 예상 시간/ : /^예상 시간/)
      if (bars) { await page.clock.fastForward(4 * 60000); assert.equal(await say(page, KEYS), want) }
      if (i === 1) { await open(page, KEYS); assert.match(await box(page).locator('[data-ef-sub]').textContent(), /넣었어요\.답 기다림 · 멈춘 때 .+ · 질문에 답하면/) }
      await ctx.close()
    }
  })

  await check('(v1.44) 남은 시간 — 넘긴 만큼 붉은 띠: 4분의 1을 넘기면 띠도 4분의 1, 한 바퀴를 넘으면 꽉 차고 글로 알림, 굵기도 다름', async () => {
    const band = (n) => n.locator('.ef-ra').evaluate((g) => { const c = getComputedStyle(g), v = getComputedStyle(document.documentElement).getPropertyValue('--crit'), t = document.createElement('i'); t.style.color = v; document.body.append(t); const red = getComputedStyle(t).color; t.remove(); return { dash: g.getAttribute('stroke-dasharray'), red: c.stroke === red, w: parseFloat(c.strokeWidth) } })
    for (const [i, [m, want, dash, name]] of [[75, '1시간 15분 걸림 · 15분 넘김', '25.0 100', '예상 시간을 25% 넘김'], [120, '2시간 걸림 · 1시간 넘김', '100.0 100', '예상 시간의 두 배 이상 걸림'], [200, '3시간 20분 걸림 · 2시간 20분 넘김', '100.0 100', '예상 시간의 두 배 이상 걸림']].entries()) {
      const { ctx, page } = await start('over-' + i, undefined, withCells({ [KEYS]: ['', '가는 중 · ' + at(m)], [SYNC]: ['', '가는 중 · ' + at(15)] }))
      assert.equal(await say(page, KEYS), want)
      const over = await band(pill(page, KEYS)), go = await band(pill(page, SYNC))
      assert.equal(over.dash, dash)
      assert.deepEqual([over.red, go.red, go.dash], [true, false, '75.0 100'], '남은 것과 넘친 것은 색이 다르다')
      assert.ok(over.w > go.w, '굵기도 다르다')
      assert.equal((await ringOf(pill(page, KEYS))).name, name)
      if (!i) { await open(page, KEYS); await box(page).evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' })); await shot(page, 'effort-over-1280.png') }
      await ctx.close()
    }
  })

  await check('(v1.44) 남은 시간 — 시작을 모르면 「예상 약」만, 끝난 일에는 없음, 옛 수집기 시트와 모르는 꼴에도 깨지지 않음', async () => {
    const { ctx, page } = await start('left-none', undefined, withCells({ [SYNC]: ['', ''], [KEYS]: ['20 · 45 · 70 · 적음 · 7 · ' + at(60), '모르는 꼴 · 3'], [LINK]: ['', '끝'] }))
    assert.equal(await say(page, SYNC), '예상 약 1시간')
    assert.equal(await say(page, KEYS), '예상 약 45분(자료 적음)')
    assert.equal((await ringOf(pill(page, KEYS))).shown, false, '줄일 것이 없으면 링도 없다')
    assert.equal(await pill(page, LINK).count(), 0)
    await open(page, SYNC)
    assert.equal(await box(page).locator('.ef-now').count(), 0)
    await ctx.close()
    const again = await start('left-again', undefined, withCells({ [KEYS]: ['', '끝'] }))
    assert.equal(await pill(again.page, KEYS).count(), 0, '검수 뒤 다시 구현 중이 되어도 새로 세지 않음')
    await again.ctx.close()
    const ex = example(), n = ex.effort.effort.header.indexOf('일한 시간')
    ex.effort.effort.header.splice(n, 1); ex.effort.effort.rows.forEach((r) => r.splice(n, 1))
    const old = await start('left-old', undefined, ex, '1.43')
    assert.match(await say(old.page, KEYS), /^예상 약 /)
    await old.ctx.close()
  })

  await check('(v1.44) 남은 시간 — 수집이 끊기면 15분 뒤에 서고, 움직임 줄이기 설정이면 링이 미끄러지지 않으며, 시계는 하나', async () => {
    const { ctx, page } = await start('left-cut', { reducedMotion: 'reduce' }, withCells({ [KEYS]: ['60 · 300 · 400 · 식 · 90 · ' + at(60), '가는 중 · ' + at(28)] }))
    assert.equal(await pill(page, KEYS).locator('.ef-ra').evaluate((n) => getComputedStyle(n).transitionDuration), '0s')
    await page.clock.fastForward(40 * 60000)
    assert.equal(await say(page, KEYS), '42분 걸림 · 약 4시간 18분 남음')
    await page.evaluate(() => { window.__iv = 0; const f = window.setInterval; window.setInterval = (...a) => { window.__iv++; return f(...a) }; window.__cb.effort.tick() })
    await page.clock.fastForward(60000)
    assert.equal(await page.evaluate(() => window.__iv), 0)
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — 재지 못한 일은 까닭을 말함(예상이 있을 때 · 없을 때)', async () => {
    const ex = example(), H = ex.effort.effort.header, col = (n) => H.indexOf(n)
    for (const r of ex.effort.effort.rows) {
      if (r[0] === LINK || r[0] === DONE) r[col('실제')] = '? ·  · 맡긴 기록이 없음'
      if (r[0] === DONE) r[col('예상')] = ''
    }
    const { ctx, page } = await start('lost', undefined, ex)
    for (const k of [LINK, DONE]) {
      await open(page, k)
      assert.equal(await box(page).locator('[data-ef-lost]').textContent(), '실제 시간은 알 수 없어요 — 맡긴 기록이 없음.')
      assert.equal(await box(page).locator('[data-ef-real]').count(), 0)
      assert.equal(await box(page).locator('[data-ef-est]').count(), k === LINK ? 1 : 0)
    }
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — PO 가 모델 · 깊이 · 시안을 바꾸면 받은 사건 effort 한 줄, 같은 값이면 닫힘', async () => {
    const { ctx, page, sent } = await start('pick')
    await open(page, SYNC)
    const b = box(page)
    await b.locator('[data-ef-open]').click()
    assert.equal(await b.locator('[data-ef-save]').isDisabled(), true)
    assert.equal(await b.locator('[data-ef-sel="effort"]').inputValue(), 'xhigh')
    await b.locator('[data-ef-sel="model"]').selectOption('fable')
    await b.locator('[data-ef-sel="effort"]').selectOption('')
    await b.locator('[data-ef-sel="ui"]').selectOption('off')
    await b.locator('[data-ef-save]').click()
    await b.locator('[data-ef-busy]').waitFor()
    for (let i = 0; i < 50 && !sent().length; i++) await page.waitForTimeout(100)
    assert.deepEqual(sent(), [[SYNC, 'effort', 'model=fable effort=ai ui=off']])
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — 새 요청에서 고르면 첫 줄 낱말로, 고르지 않으면 옛 꼴 그대로, 보낸 뒤에는 AI 추천으로', async () => {
    const { ctx, page, sent } = await start('new')
    const send = async (text) => { await page.locator('#nrText').fill(text); await page.locator('#nrSend').click(); await page.locator('#newDrawer').waitFor({ state: 'hidden' }) }
    await page.locator('#newReqBtn').click()
    assert.equal(await page.locator('[data-ef-sum]').textContent(), 'AI 추천')
    await send('빈 폴더에 안내 글을 넣어 주세요')
    assert.equal(sent()[0][2], 'review=none\n\n빈 폴더에 안내 글을 넣어 주세요')
    await page.locator('#newReqBtn').click()
    await page.locator('.ef-pick summary').click()
    assert.ok((await page.locator('[data-ef-sel="new-model"] option').allTextContents()).some((t) => /Fable .*직접 선택만/.test(t)))
    await page.locator('[data-ef-sel="new-model"]').selectOption('opus')
    await page.locator('[data-ef-sel="new-effort"]').selectOption('max')
    await page.locator('[data-ef-sel="new-ui"]').selectOption('on')
    assert.equal(await page.locator('[data-ef-sum]').textContent(), '모델 Opus · 생각 깊이 최대 · 화면부터 보기')
    await page.locator('#efNew').evaluate((n) => n.scrollIntoView({ block: 'center' }))
    await page.waitForTimeout(300)
    await shot(page, 'effort-new-1280.png')
    await send('달력 보기를 더해 주세요')
    assert.equal(sent()[1][2], 'review=none model=opus effort=max ui=on\n\n달력 보기를 더해 주세요')
    const p = await page.evaluate((t) => window.__cb.state.localEv.map((e) => e.text).includes(t), sent()[1][2])
    assert.ok(p)
    await page.locator('#newReqBtn').click()
    assert.equal(await page.locator('[data-ef-sum]').textContent(), 'AI 추천')
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — 화면 시안 사진이 물음에 함께 보이고, 그 자리에서 답한다', async () => {
    const { ctx, page } = await start('mock')
    await page.evaluate((k) => window.__cb.open(k), SYNC)
    const card = page.locator(`#drawer .ask-box .q-card[data-ask="${Q}"]`)
    await card.waitFor()
    assert.equal(await card.locator('.ef-pic').count(), 2)
    assert.equal(await card.locator('.ef-pic').first().getAttribute('href'), 'https://drive.google.com/file/d/mockpicture01/view')
    await page.waitForTimeout(300)
    await shot(page, 'effort-mock-1280.png')
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — 통계: 틀린 정도 · 범위에 든 비율 · 점 · 요인마다의 가중치 · 뺀 요인 · 다시 맞춘 기록', async () => {
    const { ctx, page } = await start('stats')
    await toStats(page)
    const f = await page.evaluate(() => window.__cb.effort.fitOf())
    assert.equal(f.kind, '식')
    assert.ok(f.err < f.base)
    assert.equal(await page.locator('[data-ef-dot]').count(), f.points.length)
    assert.equal(await page.locator('[data-ef-part]').count(), f.parts.length)
    assert.match(await page.locator('[data-ef-tile="err"]').textContent(), /1\.\d+배/)
    assert.match(await page.locator('#efBody').textContent(), /뺀 조건·까닭: 생각 깊이/)
    assert.match(await page.locator('#efBody').textContent(), /새 방법으로 바꿈/)
    assert.match(await page.locator('[data-ef-tile="live"]').textContent(), /[12] \/ 2/)
    await page.locator('[data-ef-dot]').nth(20).hover()
    assert.match(await page.locator('#efDots .tp-tip').textContent(), /예상 .+실제/)
    await page.mouse.move(5, 5)
    await page.waitForTimeout(200)
    await shot(page, 'effort-stats-1280.png')
    await ctx.close()
  })

  await check('(v1.43) 예상 시간 — 자료가 적으면 적다고 말하고, 옛 수집기 시트에서는 보이지 않으며 요청 꼴도 그대로', async () => {
    const few = await start('few', undefined, effortExample(NOW, true))
    assert.equal(await few.page.locator('.ef-pill').count(), 0)
    await open(few.page, SYNC)
    assert.match(await box(few.page).locator('[data-ef-none]').textContent(), /견줄 지난 일이 \d건뿐/)
    await toStatsClosed(few.page)
    assert.match(await few.page.locator('[data-ef-few]').textContent(), /아직 30건 미만/)
    await few.ctx.close()
    const old = await start('old', undefined, example(), '1.42', { effort: false })
    assert.equal(await old.page.locator('.ef-pill').count(), 0)
    await old.page.locator('#newReqBtn').click()
    assert.equal(await old.page.locator('#efNew').isVisible(), false)
    await old.page.locator('#nrText').fill('옛 수집기로 보내기')
    await old.page.locator('#nrSend').click()
    await old.page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.equal(old.sent()[0][2], 'review=none\n\n옛 수집기로 보내기')
    await old.page.locator('#statsViewBtn').click()
    assert.equal(await old.page.locator('#efCard').isVisible(), false)
    await old.ctx.close()
  })
  async function toStatsClosed(page) { await page.locator('#drawer .close').click(); await toStats(page) }

  await check('(v1.43) 예상 시간 — 휴대폰 390(밝게 · 어둡게) · 1280 어둡게에서 넘치지 않음', async () => {
    for (const [tag, opt] of [['390', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }],
      ['390-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }], ['1280-dark', { colorScheme: 'dark' }]]) {
      const { ctx, page } = await start(tag, opt, withCells({ [SYNC]: ['', '멈춤 · 1680 · 답 · ' + at(25)], [KEYS]: ['20 · 60 · 100 · 적음 · 7 · ' + at(60), '가는 중 · ' + at(72)] }))
      for (const k of [SYNC, KEYS]) {
        await page.locator(`.kc[data-key="${k}"]`).scrollIntoViewIfNeeded()
        const fit = await pill(page, k).evaluate((n) => { const a = n.getBoundingClientRect(), b = n.closest('.kc').getBoundingClientRect(); return a.right <= b.right && n.scrollWidth <= n.clientWidth + 1 })
        assert.ok(fit, tag + ' 카드 밖으로 넘침 ' + k)
        await shot(page.locator(`.kc[data-key="${k}"]`), `effort-card-${k.split('/')[1]}-${tag}.png`)
      }
      await page.locator('#newReqBtn').click()
      await page.locator('.ef-pick summary').click()
      await page.locator('#efNew').evaluate((n) => n.scrollIntoView({ block: 'center' }))
      await page.waitForTimeout(300)
      await shot(page, `effort-new-${tag}.png`)
      await page.locator('[data-nr-close]').last().click()
      await open(page, SYNC)
      await shot(page, `effort-mock-${tag}.png`)
      await box(page).evaluate((n) => n.previousElementSibling.scrollIntoView({ block: 'start' }))
      await shot(page, `effort-detail-${tag}.png`)
      const over = await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth)
      assert.ok(over <= 0, tag + ' 서랍 가로 넘침 ' + over)
      await page.locator('#drawer .close').click()
      await toStats(page)
      await page.waitForTimeout(200)
      await shot(page, `effort-stats-${tag}.png`)
      await noOverflow(page, 'effort-stats-' + tag)
      await ctx.close()
    }
  })
}
