// (2026-12-30 card-detail-outputs-first) 자세히 보기의 탭 — 첫 탭은 늘 「결과」 · 탭마다 든 칸 · 머리의 작은 표시 · 사람이 할 일 띠 · 1분 읽기에도 그대로. test.mjs 가 끝에서 부른다.
//   ONLY='자세히의 탭' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 지어낸 노트 앱의 카드에 지금까지의 칸을 모두 채운 한 벌(everything)로 본다. 규칙은 docs/CONTRACT.md 「자세히 보기의 탭」.
import assert from 'node:assert/strict'
import { impactExample } from './example.mjs'
import { effortExample } from './effort.test.mjs'
import { cells, RECORDS } from './results.test.mjs'
import { picture } from './pics.test.mjs'

const GUIDE = 'book/onboarding-guide', TRASH = 'notes/add-trash-bin', LIMIT = 'notes/attachment-size-limit', INDEX = 'notes/search-index-rebuild', SYNC = 'notes/offline-sync', KEYS = 'notes/keyboard-shortcuts',
  LINK = 'notes/share-link-expiry', GLOSSARY = 'book/glossary', PRINT = 'notes/print-margins', TABLES = 'notes/note-tables', DARK = 'notes/dark-theme-tokens', FAQ = 'book/old-faq-cleanup'
export function everything(now) {
  const ex = effortExample(now), im = impactExample(now), from = (k) => im.snapshot.changes.find((c) => c.key === k)
  for (const c of ex.snapshot.changes) { const x = from(c.key); if (x) for (const f of ['waits', 'preflight', 'prior', 'impactLevel']) if (x[f] !== undefined) c[f] = x[f] }
  ex.constitutions = im.constitutions
  ex.docs = im.docs
  return ex
}
export function everythingBook(h, edit, records = RECORDS) {
  const ex = everything(h.NOW)
  if (edit) edit(ex)
  const b = h.toSheet(ex, { contract: '1.44' }), got = cells(records), t = b['변경'], n = t[0].length
  t.forEach((r, i) => { while (r.length < n) r.push(''); r.push(i ? (got[r[0]] || { cell: '' }).cell : '결과물'); if (got[r[0]]) r[16] = got[r[0]].videos })
  return b
}

export async function detailOrderTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, NOW, kstIso } = h
  const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  const start = async (tag, opt = {}, edit, init) => {
    const r = await newPage('detail-' + tag, opt, { folds: 'default' }, init)
    await r.ctx.route(/^https:\/\/(drive|docs)\.google\.com\//, (q) => { const id = new URL(q.request().url()).searchParams.get('id'); return id ? q.fulfill({ contentType: 'image/svg+xml', body: picture('mockpicture0' + (1 + id.length % 5), 1280) }) : q.fulfill({ contentType: 'text/html', body: '' }) })
    r.st.book = everythingBook(h, edit)
    await signIn(r.page); await boardReady(r.page); await hideToast(r.page)
    return r
  }
  const open = async (page, k) => { await page.evaluate((x) => window.__cb.open(x), k); await page.locator(`#drawer .detail[data-key="${k}"]`).waitFor(); await page.waitForTimeout(150) }
  const tabs = (page) => page.locator('#drawer .d-tabs .tab').evaluateAll((n) => n.map((x) => x.dataset.tab))
  const on = (page) => page.locator('#drawer .d-tabs .tab[aria-selected="true"]').getAttribute('data-tab')
  const tab = async (page, id) => { await page.locator(`#drawer .d-tabs .tab[data-tab="${id}"]`).click(); assert.equal(await on(page), id) }
  const settled = (page) => page.waitForFunction(() => !/읽는 중/.test(document.querySelector('#drawer .d-panel:not([hidden])').innerText))
  const parts = (page) => page.evaluate(() => [...document.querySelectorAll('#drawer .d-part')].filter((n) => n.offsetHeight > 0).map((n) => n.dataset.part))
  const fold = (page, k) => page.locator(`#drawer .d-fold[data-fold="${k}"]`)
  const opened = (page) => page.evaluate(() => [...document.querySelectorAll('#drawer .d-fold[open]')].filter((n) => n.offsetHeight > 0).map((n) => n.dataset.fold).sort())
  const brief = async (page, k) => (await fold(page, k).locator(':scope > summary .d-brief').textContent()).replace(/\s+/g, ' ').trim()
  const minute = async (page) => { await page.clock.runFor(61000); await page.waitForTimeout(250) }
  const hangs = (page) => page.locator('#drawer .d-hang').evaluateAll((n) => n.map((x) => x.dataset.hang))
  const inView = (page, sel) => page.waitForFunction((q) => { const n = document.querySelector('#drawer ' + q); if (!n) return false; const b = document.querySelector('#drawerBody').getBoundingClientRect(), r = n.getBoundingClientRect(); return r.height > 0 && r.bottom > b.top && r.top < b.bottom - 20 }, sel)

  await check('자세히의 탭 — 어느 단계든 처음 열리는 탭은 「결과」이고, 있는 문서만 정한 차례로', async () => {
    const { ctx, page } = await start('order')
    const WANT = {
      [TRASH]: ['result', 'proposal', 'design', 'spec', 'mid', 'tasks', 'record', 'more'], [GLOSSARY]: null, [PRINT]: null, [SYNC]: null, [LINK]: null, [KEYS]: null, [GUIDE]: null, [INDEX]: null, [LIMIT]: null, [TABLES]: null, [DARK]: null, [FAQ]: null,
    }
    const RANK = ['result', 'proposal', 'design', 'spec', 'mid', 'research', 'tasks', 'record', 'more']
    for (const [k, want] of Object.entries(WANT)) {
      await open(page, k); await settled(page)
      const got = await tabs(page)
      if (want) assert.deepEqual(got, want, k)
      const at = got.map((x) => RANK.indexOf(x.split(':')[0]))
      assert.ok(at.every((x, i) => x >= 0 && (!i || x >= at[i - 1])), k + ' ' + got.join(' '))
      assert.equal(await on(page), 'result', k)
      assert.equal(await page.locator('#drawer .d-panel:visible').count(), 1, '한 번에 한 탭만')
      assert.ok((await page.locator('#drawer .d-panel:visible').innerText()).trim().length > 5, k + ' 빈 결과 탭 없음')
      const seen = await parts(page)
      assert.deepEqual(seen.filter((x) => !['result', 'done', 'ask', 'stop', 'deploy', 'acts', 'market', 'video'].includes(x)), [], k + ' 결과 탭에 다른 칸 없음')
      assert.equal(seen[0], 'result', k)
      assert.equal(await page.locator('#drawer :is(.ck-box, .va-box, .il-box, .pg-box, .pr-box, .ef-box):visible').count(), 0, k + ' 근거와 기록은 처음에 보이지 않음')
    }
    await ctx.close()
  })

  await check('자세히의 탭 — 머리에는 단계 · BV 숫자 · 영향 수준 표시만, 누르면 근거가 펴지고 비슷한 일은 그 안에서도 접힘', async () => {
    const { ctx, page } = await start('head')
    await open(page, LINK); await settled(page)
    const mark = (k) => page.locator(`#drawer .d-mark[data-pop="${k}"]`)
    assert.equal((await mark('value').innerText()).replace(/\s+/g, ' ').trim(), 'BV 26')
    assert.match(await mark('impact').innerText(), /API 바꿈/)
    assert.equal(await mark('impact').locator('.il-bang').getAttribute('aria-label'), '예상과 다름')
    await shot(page, 'detail-link-1280-light.png')
    await mark('value').click()
    assert.equal(await mark('value').getAttribute('aria-expanded'), 'true')
    assert.equal(await page.locator('#drawer .va-box').isVisible(), true)
    const sim = page.locator('#drawer details.va-sim')
    assert.equal(await sim.evaluate((n) => n.open), false)
    await sim.locator('summary').click()
    assert.equal(await sim.evaluate((n) => n.open && n.children.length > 1), true)
    await shot(page, 'detail-value-1280-light.png')
    await mark('impact').click()
    assert.equal(await page.locator('#drawer .va-box').isVisible(), false, '한 번에 하나')
    assert.equal(await page.locator('#drawer .il-box').isVisible(), true)
    await mark('impact').focus(); await page.keyboard.press('Enter')
    assert.equal(await page.locator('#drawer .d-pop:visible').count(), 0)
    await mark('value').click()
    await open(page, SYNC)
    assert.equal(await page.locator('#drawer .d-pop:visible').count(), 0, '다른 카드에서는 다시 숫자만')
    await ctx.close()
  })

  await check('자세히의 탭 — 결과가 없으면 「아직 결과가 없어요」와 지금 하는 일 한 줄, 있으면 결과물 · PR · 검수 요청', async () => {
    const { ctx, page } = await start('result')
    await open(page, KEYS); await settled(page)
    const box = page.locator('#drawer .res-box')
    assert.match(await box.innerText(), /^아직 결과가 없어요\. 지금: 도움말 창의 단축키 표를 휴대폰에서 확인/)
    assert.equal(await box.locator('> *').count(), 1, '한 줄만')
    await shot(page, 'detail-early-1280-light.png')
    await open(page, PRINT)
    assert.match(await box.innerText(), /^아직 결과가 없어요\. \S/)
    await open(page, LIMIT)
    assert.match(await box.innerText(), /결과물 없음 — 서버 설정만 바뀌어/)
    await open(page, TRASH); await settled(page)
    assert.equal(await box.locator('.vcard').first().isVisible(), true)
    assert.equal(await box.locator('[data-res-pr]').getAttribute('href'), 'https://github.com/example-org/notes-app/pull/41')
    await open(page, SYNC)
    assert.match(await page.locator('#drawer [data-part="result"] > .sec-title').innerText(), /^지금까지 나온 결과/)
    await open(page, DARK)
    assert.match(await page.locator('#drawer .rc-box').innerText(), /^(반영 결과|끝난 날짜)/)
    await shot(page, 'detail-ended-1280-light.png')
    await ctx.close()
  })

  await check('자세히의 탭 — 조사는 보고서의 결론 첫머리가 결과 탭에 글로 보이고, 단추로 전체 보고서 탭을 연다', async () => {
    const REPORT = '# 붙임 파일 크기 조사\n\n2026-12-05 · 재어 본 저장소: 노트 앱\n\n**결론: 한도를 두 배로 올려도 된다. 저장 비용은 한 달에 만 원 안쪽이다.**\n\n- 느려지는 것은 휴대폰 올리기뿐이다.\n\n## 1. 어떻게 쟀나\n\n본문입니다.\n'
    const forms = { 결론이앞: [REPORT, /^결론: 한도를 두 배로 올려도 된다/, /어떻게 쟀나|재어 본 저장소/],
      결론절: ['# 조사\n\n2026-12-05\n\n## 1. 방법\n\n재는 방법.\n\n## 2. 결론\n\n이대로 간다.\n\n## 3. 부록\n\n끝.\n', /^이대로 간다\./, /재는 방법|끝\./],
      머리글: ['# 조사\n\n' + '한도를 올려도 되는지 세 가지로 쟀고 모두 괜찮았다. '.repeat(8) + '\n\n## 방법\n\n재는 방법.\n', /^한도를 올려도 되는지/, /재는 방법/],
      짧은머리: ['# 조사\n\n2026-12-05\n\n## 세 줄 답\n\n올려도 된다.\n\n## 방법\n\n재는 방법.\n', /올려도 된다\./, /재는 방법/],
      보통문장: ['# 조사\n\n' + '한도를 세 가지로 쟀다. '.repeat(12) + '\n\n결론적으로 말하기는 이르다.\n\n## 요약하면 이렇다\n\n표를 본다.\n', /^한도를 세 가지로 쟀다[\s\S]*결론적으로/, /표를 본다/] }
    for (const [tag, [body, yes, no]] of Object.entries(forms)) {
      const { ctx, page } = await start('lead-' + tag, tag === '결론이앞' ? PHONE : {}, (ex) => {
        const c = ex.snapshot.changes.find((x) => x.key === LIMIT); c.type = '조사'
        ex.docs[LIMIT] = (ex.docs[LIMIT] || []).concat([{ doc: 'research:20261205-size.md', body }])
      })
      await open(page, LIMIT)
      const lead = page.locator('#drawer .res-lead')
      await lead.locator('.res-lead-t').waitFor()
      const text = await lead.locator('.res-lead-t').innerText()
      assert.match(text, yes, tag); assert.doesNotMatch(text, no, tag)
      if (tag === '결론이앞') {
        const box = await lead.locator('.res-lead-t').boundingBox()
        assert.ok(box.y < 500, '휴대폰 첫 화면에 결론의 첫 줄 ' + box.y)
        await shot(page, 'detail-research-390-light.png')
      }
      await lead.locator('[data-lead-open]').click()
      assert.equal(await on(page), 'research:20261205-size')
      assert.match(await page.locator('#drawer .d-panel:visible').innerText(), /조사/)
      await ctx.close()
    }
  })

  await check('자세히의 탭 — 가정과 구현 전 확인은 spec 탭에: 「아니에요」는 그대로 되고, 스펙 문서가 없으면 가정만 있는 spec 탭', async () => {
    const { ctx, page } = await start('spec', {}, (ex) => { ex.docs[TABLES] = ex.docs[TABLES].filter((d) => !d.doc.startsWith('spec:')); const c = ex.snapshot.changes.find((x) => x.key === TABLES); if (c.docs) c.docs.specs = [] })
    await open(page, LINK); await settled(page)
    await tab(page, 'spec')
    const box = page.locator('#drawer .ck-box')
    assert.equal(await box.isVisible(), true)
    assert.equal(await page.evaluate(() => { const a = document.querySelector('#drawer .ck-box'), b = document.querySelector('#drawer [data-doc-of="spec"]'); return !!(a.compareDocumentPosition(b) & 4) }), true, '가정이 스펙 글보다 먼저')
    await page.waitForFunction(() => document.querySelector('#drawer [data-doc-of="spec"] .md'))
    await shot(page, 'detail-spec-1280-light.png')
    await box.locator('[data-ck-say]').first().click()
    await page.waitForFunction(() => { const t = document.querySelector('#drawer .fb-box textarea'); return t && t.offsetHeight > 0 && /^가정 /.test(t.value) }, null, { timeout: 5000 })
    assert.equal(await on(page), 'result', '피드백 칸이 있는 탭으로')
    await open(page, TABLES); await settled(page)
    assert.ok((await tabs(page)).includes('spec'))
    await tab(page, 'spec')
    assert.equal(await box.isVisible(), true)
    await ctx.close()
  })

  await check('자세히의 탭 — 스펙이 여럿이면 spec 탭 안에서 고른다', async () => {
    const { ctx, page } = await start('specs', {}, (ex) => { ex.docs[TRASH] = ex.docs[TRASH].concat([{ doc: 'spec:trash-limit', body: '# 휴지통 한도\n\n서른 날 뒤에 지운다.' }]); const c = ex.snapshot.changes.find((x) => x.key === TRASH); c.docs.specs = ['trash-bin', 'trash-limit'] })
    await open(page, TRASH); await settled(page); await tab(page, 'spec')
    const subs = page.locator('#drawer .d-sub')
    assert.deepEqual(await subs.allTextContents(), ['trash-bin', 'trash-limit'])
    await subs.nth(1).click()
    assert.match(await page.locator('#drawer .d-spec').innerText(), /서른 날 뒤에 지운다/)
    assert.deepEqual(await subs.evaluateAll((n) => n.map((x) => x.getAttribute('aria-pressed'))), ['false', 'true'])
    await tab(page, 'design'); await tab(page, 'spec')
    assert.match(await page.locator('#drawer .d-spec').innerText(), /서른 날 뒤에 지운다/, '고른 것이 남는다')
    await ctx.close()
  })

  await check('자세히의 탭 — 진행 상황은 「중간 결과」에: 사진과 보고가 위, 명령 기록은 맨 아래 접힌 줄', async () => {
    const { ctx, page } = await start('mid')
    await open(page, SYNC); await settled(page); await tab(page, 'mid')
    const box = page.locator('#drawer .pg-box')
    assert.match(await box.innerText(), /방향 바꿈[\s\S]*부딪친 문단은 화면을 띄우지 않고 둘 다 남긴 뒤 표시만 한다/)
    const kids = await box.evaluate((n) => [...n.children].map((x) => x.classList[0]))
    assert.equal(kids.at(-1), 'pg-log'); assert.ok(kids.indexOf('pg-plan') < kids.indexOf('pg-log'))
    if (kids.includes('pg-thumb')) assert.equal(kids[0], 'pg-thumb')
    const log = box.locator('.pg-log')
    assert.equal(await log.evaluate((n) => n.open), false)
    assert.match(await log.locator('summary').innerText(), /^명령 기록 \d+개$/)
    await shot(page, 'detail-mid-1280-light.png')
    await log.locator('summary').click()
    assert.equal(await box.locator('.pg-recent').isVisible(), true)
    assert.match(await brief(page, 'effort'), /남음/)
    await ctx.close()
  })

  await check('자세히의 탭 — 탭 줄 위의 띠: 답할 것 · 문서 승인 · 막힘 · 병합 실패 · 검수, 한 줄씩이고 누르면 그 자리', async () => {
    const { ctx, page, st } = await start('hang', {}, (ex) => { const c = ex.snapshot.changes.find((x) => x.key === LINK), p = c.progress.plan; p.last = p.history.find((x) => x.kind === 'blocked'); c.waits = [] })
    await open(page, LINK); await settled(page)
    assert.deepEqual(await hangs(page), ['ask', 'blocked'])
    const hang = page.locator('#drawer .d-hang')
    assert.match(await hang.nth(1).textContent(), /^막힘 만료 시각 시험이 실패한다 — 시험 서버의 시계가/)
    assert.ok((await hang.evaluateAll((n) => n.map((x) => x.offsetHeight))).every((h) => h < 44), '한 줄')
    await hang.nth(1).click(); assert.equal(await on(page), 'mid'); await inView(page, '[data-part="progress"]')
    await hang.nth(0).click(); assert.equal(await on(page), 'result'); await inView(page, '[data-part="ask"]')
    st.book['승인 요청'] = st.book['승인 요청'].filter((r) => r[0] !== 'A-1205-12')
    await minute(page)
    await page.waitForFunction(() => document.querySelectorAll('#drawer .d-hang[data-hang="ask"]').length === 0)
    await open(page, TABLES); await settled(page)
    assert.ok((await hangs(page)).includes('approve'))
    await page.locator('#drawer .d-hang[data-hang="approve"]').click()
    assert.ok(['proposal', 'design', 'spec'].includes(await on(page)), '차례인 문서의 탭')
    await inView(page, '.appr-box .appr-list')
    assert.deepEqual(await opened(page).then((x) => x.filter((y) => y === 'approve')), ['approve'])
    await shot(page, 'detail-review-1280-light.png')
    await open(page, INDEX)
    assert.match(await page.locator('#drawer .d-hang[data-hang="blocked"]').innerText(), /^병합 실패 \S/)
    await shot(page, 'detail-merge-failed-1280-light.png')
    await open(page, TRASH)
    await page.locator('#drawer .d-hang[data-hang="review"]').click()
    await inView(page, '.acts [data-act="accept"]')
    await open(page, DARK)
    assert.deepEqual(await hangs(page), [], '끝난 change 에는 띠가 없다')
    await ctx.close()
  })

  await check('자세히의 탭 — 카드의 「대기 중」 줄 · 물음의 「전체 문서 열기」가 맞는 탭을 열고, 다시 열면 「결과」부터', async () => {
    const { ctx, page } = await start('waits')
    await page.locator(`.wt-line[data-wt="wait"][data-wt-to="${SYNC}"]:visible`).first().click()
    await page.locator(`#drawer .detail[data-key="${SYNC}"]`).waitFor()
    await inView(page, '[data-part="deps"] .wt-box')
    assert.equal(await on(page), 'more'); assert.deepEqual(await opened(page), ['deps'])
    await settled(page); assert.equal(await on(page), 'more', '문서를 읽은 뒤에도')
    assert.equal(await page.evaluate(() => localStorage.getItem('change-board-folds')), null)
    await page.keyboard.press('Escape')
    await open(page, SYNC); assert.equal(await on(page), 'result')
    // 물음이 가리킨 문서 — 문서를 읽기 전에 불러도 그 탭으로
    const doc = page.locator('#drawer [data-ask-doc-open]')
    if (await doc.count()) { const id = await doc.first().getAttribute('data-ask-doc-open'); await page.locator('#drawer details.q-more[data-ask-doc] summary').first().click(); await doc.first().click(); await page.waitForFunction((x) => document.querySelector('#drawer .d-tabs .tab[aria-selected="true"]').dataset.tab === x, id.split(':')[0]) }
    await ctx.close()
  })

  await check('자세히의 탭 — 목록에서 접었다 다시 펼쳐도 「결과」부터, 머리의 표시도 접혀 있음', async () => {
    const { ctx, page } = await start('list')
    await page.locator('#viewSeg [data-view="list"]').click()
    const card = page.locator(`.lv-card[data-key="${LINK}"]`), now = () => card.locator('.d-tabs .tab[aria-selected="true"]').getAttribute('data-tab')
    const flip = () => card.locator('.lv-toggle').click()
    await flip(); assert.equal(await now(), 'result')
    await card.locator('.tab[data-tab="spec"]').click(); await card.locator('.d-mark[data-pop="value"]').click()
    assert.equal(await now(), 'spec'); assert.equal(await card.locator('.d-pop:visible').count(), 1)
    await flip(); await flip()
    assert.equal(await now(), 'result'); assert.equal(await card.locator('.d-pop:visible').count(), 0)
    // 서랍에서 보던 탭도 목록으로 이어지지 않는다
    await flip(); await open(page, LINK); await tab(page, 'mid'); await page.keyboard.press('Escape'); await flip()
    assert.equal(await now(), 'result')
    await ctx.close()
  })

  await check('자세히의 탭 — 자판: 화살표로 옮기고, 탭 줄은 굴려도 위에 붙어 있음', async () => {
    const { ctx, page } = await start('keys')
    await open(page, TRASH); await settled(page)
    await page.locator('#drawer .tab[data-tab="result"]').focus()
    await page.keyboard.press('ArrowRight'); assert.equal(await on(page), 'proposal')
    await page.keyboard.press('End'); assert.equal(await on(page), 'more')
    await page.keyboard.press('Home'); assert.equal(await on(page), 'result')
    await tab(page, 'design'); await page.waitForTimeout(400)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 500 })
    const gap = () => page.evaluate(() => document.querySelector('#drawer .d-tabs').getBoundingClientRect().top - document.querySelector('#drawerBody').getBoundingClientRect().top)
    assert.ok(Math.abs(await gap()) < 2)
    await tab(page, 'proposal')
    assert.ok(await page.evaluate(() => { const b = document.querySelector('#drawerBody').getBoundingClientRect(), p = document.querySelector('#drawer .d-panel:not([hidden])').getBoundingClientRect(); return p.top >= b.top - 2 }), '새 탭의 처음부터')
    await ctx.close()
  })

  await check('자세히의 탭 — 편 칸은 종류마다 기억하고, 새로 고쳐도 다른 카드에서도 그대로', async () => {
    const { ctx, page } = await start('remember')
    await open(page, LINK); await tab(page, 'more')
    assert.deepEqual(await opened(page), [])
    await fold(page, 'info').locator(':scope > summary').click()
    await open(page, SYNC); await tab(page, 'more')
    assert.deepEqual(await opened(page), ['info'], '다른 카드에서도')
    await page.reload(); await boardReady(page); await open(page, SYNC); await tab(page, 'more')
    assert.deepEqual(await opened(page), ['info'], '새로 고쳐도')
    await fold(page, 'info').locator(':scope > summary').focus(); await page.keyboard.press('Enter')
    assert.deepEqual(await opened(page), [], '키보드로 접기')
    assert.deepEqual(await page.evaluate(() => JSON.parse(localStorage.getItem('change-board-folds'))), {})
    await ctx.close()
  })

  await check('자세히의 탭 — 1분마다 다시 읽어도 보던 탭과 편 표시 그대로, 글을 쓰는 중이면 다시 그리지 않음', async () => {
    const { ctx, page, st } = await start('minute')
    await open(page, SYNC); await settled(page)
    await page.locator('#drawer .d-mark[data-pop="impact"]').click(); await tab(page, 'mid')
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 0 })
    const row = () => st.book['변경'].find((r) => r[0] === SYNC), title = row()[3]
    row()[3] = title + ' (고침)'; row()[6] = kstIso(NOW + 30000)
    await minute(page)
    await page.waitForFunction(() => /\(고침\)/.test(document.querySelector('#drawerTitle').textContent))
    assert.equal(await on(page), 'mid', '보던 탭'); assert.equal(await page.locator('#drawer .il-box').isVisible(), true, '편 표시')
    // 아래를 읽는 중 — 자리 그대로, 띠로만
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 200 })
    const y = await page.locator('#drawerBody').evaluate((b) => b.scrollTop)
    assert.ok(y > 24)
    row()[3] = title + ' (또 고침)'
    await minute(page)
    assert.equal(await page.locator('#drawerBody').evaluate((b) => b.scrollTop), y, '읽던 자리')
    // 답을 쓰는 중 — 맨 위여도 다시 그리지 않는다
    await open(page, SYNC)
    const ta = page.locator('#drawer .detail textarea:visible').first()
    await ta.click(); await page.keyboard.type('쓰는 중인 글')
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 0 })
    row()[3] = title + ' (세 번째)'
    await minute(page)
    assert.equal(await page.evaluate(() => document.activeElement.tagName + ' ' + document.activeElement.value), 'TEXTAREA 쓰는 중인 글')
    // 목록에서 펼친 카드도 — 쓰는 동안은 그대로, 지우고 나면 다음 읽기에 새 내용
    await page.keyboard.press('Escape'); if (await page.locator('#drawer').isVisible()) await page.locator('#drawer button.close').click()
    await page.locator('#viewSeg [data-view="list"]').click()
    const card = page.locator(`.lv-card[data-key="${SYNC}"]`)
    await card.locator('.lv-toggle').click()
    const lt = card.locator('.detail textarea:visible').first()
    assert.equal(await lt.inputValue(), '쓰는 중인 글', '서랍에서 쓰던 글이 목록의 카드에도 이어진다')
    await lt.fill(''); await lt.click(); await page.keyboard.type('목록에서 쓰는 글')
    row()[3] = title + ' (네 번째)'
    await minute(page)
    assert.equal(await page.evaluate(() => document.activeElement.tagName + ' ' + document.activeElement.value), 'TEXTAREA 목록에서 쓰는 글')
    assert.doesNotMatch(await card.locator('.lv-title').innerText(), /네 번째/)
    await lt.fill(''); await lt.evaluate((n) => n.blur())
    await minute(page)
    await page.waitForFunction((k) => /네 번째/.test(document.querySelector(`.lv-card[data-key="${k}"] .lv-title`).textContent), SYNC)
    assert.equal(await card.evaluate((n) => n.classList.contains('is-open')), true)
    await ctx.close()
  })

  await check('자세히의 탭 — 문서를 읽지 못해도 결과 · 띠 · 단추는 보이고, 다시 읽으면 채워짐', async () => {
    const { ctx, page } = await start('docs-fail')
    await page.evaluate(() => { const real = window.CB_SOURCE.docs; window.__fail = true; window.CB_SOURCE.docs = (c) => (window.__fail ? Promise.reject(new Error('읽기 막힘')) : real(c)) })
    await open(page, TRASH)
    assert.equal(await page.locator('#drawer .vcard').first().isVisible(), true)
    assert.equal(await page.locator('#drawer .acts').isVisible(), true)
    await tab(page, 'design')
    assert.match(await page.locator('#drawer .d-panel:visible').innerText(), /문서를 읽지 못했어요 — 읽기 막힘/)
    await page.evaluate(() => { window.__fail = false })
    await page.locator('#drawer .d-panel:visible button', { hasText: '다시 읽기' }).click()
    await page.waitForFunction(() => document.querySelector('#drawer .d-panel:not([hidden]) .md'))
    // 보고서의 결론 자리도 — 못 읽었다고 말하고 그 자리에서 다시 읽는다
    await page.evaluate(() => { window.__fail = true })
    await open(page, SYNC)
    const lead = page.locator('#drawer .res-lead')
    await lead.locator('[data-lead-again]').waitFor()
    assert.match(await lead.innerText(), /보고서를 읽지 못했어요/)
    assert.equal(await lead.locator('[data-lead-open]').count(), 0, '갈 곳이 없는 단추는 두지 않는다')
    await page.evaluate(() => { window.__fail = false })
    await lead.locator('[data-lead-again]').click()
    await lead.locator('.res-lead-t').waitFor()
    assert.match(await lead.innerText(), /결론: 조건부 가능/)
    await ctx.close()
  })

  await check('자세히의 탭 — 사라진 칸이 없음: 예전 자세히의 칸을 탭과 표시를 모두 눌러 찾음', async () => {
    const { ctx, page } = await start('nothing-lost')
    const seen = new Set(), ALL = ['.ask-box.wait', '.d-stage', '.wt-box', '.res-box', '.il-box', '.ck-box', '.pr-box', '.ask-box.done', '.req-body', '.info-kv', '.va-box', '.ef-box', '.pg-kv', '.prov', '.vr-box', '.docs', '.appr-box', '.rs-box', '.acts']
    const look = async () => (await page.evaluate((a) => ALLOPEN() || a.filter((s) => [...document.querySelectorAll('#drawer ' + s)].some((n) => n.offsetHeight > 0)), ALL)).forEach((s) => seen.add(s))
    await page.evaluate(() => { window.ALLOPEN = () => { document.querySelectorAll('#drawer .d-fold').forEach((n) => { n.open = true }) } })
    for (const k of [SYNC, LINK, KEYS, GUIDE, TRASH, INDEX, TABLES, PRINT, GLOSSARY, DARK]) {
      await open(page, k); await settled(page)
      for (const t of await tabs(page)) { await tab(page, t); await look() }
      for (const m of await page.locator('#drawer .d-mark').all()) { await m.click(); await look() }
    }
    assert.deepEqual(ALL.filter((s) => !seen.has(s)), [])
    await ctx.close()
  })

  for (const [tag, opt] of [['1280-dark', { colorScheme: 'dark' }], ['390-light', PHONE], ['390-dark', { ...PHONE, colorScheme: 'dark' }]]) {
    await check('자세히의 탭 — ' + tag + ': 첫 화면에 탭 줄과 결과의 첫 줄, 어느 탭도 넘치지 않고 누를 만한 높이', async () => {
      const { ctx, page } = await start(tag, opt)
      for (const [name, k] of [['implementing', SYNC], ['blocked', LINK], ['early', KEYS], ['review-gate', GUIDE], ['merge-failed', INDEX], ['review', TABLES], ['ended', DARK], ['intake', GLOSSARY]]) {
        await open(page, k); await settled(page)
        await page.waitForTimeout(300)
        await shot(page, `detail-${name}-${tag}.png`)
        const y = await page.evaluate(() => { const f = (s) => document.querySelector(s).getBoundingClientRect(); return { bar: f('#drawer .d-tabs').bottom, first: f('#drawer [data-part="result"] :is(.sec-title, .res-box > *)').bottom, h: innerHeight } })
        assert.ok(y.bar < y.h && y.first < y.h - 60, name + ' ' + JSON.stringify(y))
        for (const t of await tabs(page)) {
          await tab(page, t); await page.waitForTimeout(60)
          const m = await page.evaluate(() => { const b = document.querySelector('#drawerBody'), a = document.querySelector('#drawer .tab[aria-selected="true"]').getBoundingClientRect(); return { over: b.scrollWidth - b.clientWidth, low: [...document.querySelectorAll('#drawer .d-sum')].filter((n) => n.offsetHeight && n.offsetHeight < 44).length, tab: a.left >= 0 && a.right <= innerWidth } })
          assert.deepEqual(m, { over: 0, low: 0, tab: true }, name + ' ' + t)
        }
        await noOverflow(page, 'detail-' + name + '-' + tag)
      }
      await open(page, SYNC); await tab(page, 'mid'); await page.waitForTimeout(200); await shot(page, `detail-mid-${tag}.png`)
      await tab(page, 'more'); await shot(page, `detail-folds-${tag}.png`)
      await ctx.close()
    })
  }
}
