// (2026-12-30 review-results-visible) 검수 결과물 — 카드와 자세히 맨 앞에 드라이브 영상 · 사진 · 문서, 이전 버전, 고친 것, 없는 까닭. test.mjs 가 끝에서 부른다.
//   ONLY='결과물' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 「결과물」 칸은 collector/tests/fixtures/results/*.md(실제 기록에서 뽑은 꼴 · 주소와 글은 지어낸 것)를 수집기 results.py 로 읽은 값이다.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { questionsExample } from './example.mjs'
import { picture } from './pics.test.mjs'

const GUIDE = 'book/onboarding-guide', TRASH = 'notes/add-trash-bin', LIMIT = 'notes/attachment-size-limit', INDEX = 'notes/search-index-rebuild', SYNC = 'notes/offline-sync', KEYS = 'notes/keyboard-shortcuts', PDF = 'notes/export-pdf'
const fx = (n) => fs.readFileSync(new URL(`../../collector/tests/fixtures/results/${n}.md`, import.meta.url), 'utf8')
export const RECORDS = {
  [GUIDE]: [fx('rework'), []], [TRASH]: [fx('drive-videos'), []], [LIMIT]: ['## 영상\n\n- 결과물 없음 · 서버 설정만 바뀌어 보여 줄 화면이 없다.\n', []], [INDEX]: [fx('old-only'), []],
  [SYNC]: [fx('report').replaceAll('20261229-voice', '20261205-crdt-merge'), ['20261205-crdt-merge.md']], [KEYS]: ['# 기록\n', []], [PDF]: [fx('document'), []],
}
export const cells = (records) => JSON.parse(execFileSync('python3', [new URL('./results-example.py', import.meta.url).pathname], { input: JSON.stringify(records) }).toString())
export function resultsBook(h, records = RECORDS, edit) {
  const b = h.toSheet(questionsExample(h.NOW), { contract: '1.44' }), got = cells(records), t = b['변경'], n = t[0].length
  t.forEach((r, i) => { while (r.length < n) r.push(''); r.push(i ? (got[r[0]] || { cell: '' }).cell : '결과물'); if (got[r[0]]) r[16] = got[r[0]].videos })
  if (edit) edit(b, t)
  return b
}

export async function resultsTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast } = h
  const PHONE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }
  const open = async (name, opt = {}, book = resultsBook(h), net = {}) => {
    const r = await newPage('results-' + name, opt, { book })
    r.asked = []
    await r.ctx.route(/^https:\/\/(drive|docs)\.google\.com\//, (q) => {
      const u = new URL(q.request().url()), id = u.searchParams.get('id')
      if (!id) return q.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>드라이브</title>' })
      r.asked.push(id)
      return net.fail ? q.fulfill({ status: 403, body: '' }) : q.fulfill({ contentType: 'image/svg+xml', body: picture('mockpicture0' + (1 + id.length % 5), 1280) })
    })
    await signIn(r.page); await boardReady(r.page); await hideToast(r.page)
    if (await r.page.locator('#lvList .lv-card').count()) await r.page.locator('[data-view="board"]').first().click()
    return r
  }
  const card = (page, k) => page.locator(`.kc[data-key="${k}"]`)
  const item = (page, k) => page.locator('li', { has: card(page, k) })
  const thumb = (page, k) => item(page, k).locator('.kc-vt')
  const detail = async (page, k) => { await card(page, k).click(); await page.locator('#drawer .detail').waitFor(); return page.locator('#drawer') }
  const shut = async (page) => { await page.keyboard.press('Escape'); await page.waitForFunction(() => { const d = document.querySelector('#drawer'); return !d || d.hidden || !d.offsetParent }) }

  await check('결과물 — 드라이브 영상이 카드의 대표로 · 「회사 계정」 · 고친 것 한 줄 · 새것과 이전 버전을 갈라 자세히 맨 앞에', async () => {
    const { ctx, page, asked } = await open('board')
    const t = thumb(page, GUIDE)
    assert.equal(await t.getAttribute('data-kc-video'), 'vidDemoNew0000000000000000000003', '사진이 먼저 적혔어도 데모가 대표')
    assert.equal(await t.getAttribute('href'), 'https://drive.google.com/file/d/vidDemoNew0000000000000000000003/view')
    assert.equal(await t.getAttribute('target'), '_blank')
    assert.equal(await t.locator('.kc-vt-label').textContent(), '데모 · 회사 계정')
    assert.equal(await t.locator('.kc-vt-more').textContent(), '+3')
    assert.match(await t.getAttribute('title'), /구글 드라이브 새 탭에서 열기\(회사 구글 계정으로 로그인한 브라우저에서만 열려요\) · 결과물 총 4개 · 나머지는/)
    assert.match(await card(page, GUIDE).locator('[data-kc-res="fixed"]').textContent(), /^고친 내용 테두리 — 사진에서 딴 선까지 온전히 그린다/)
    await card(page, GUIDE).scrollIntoViewIfNeeded()
    await page.waitForFunction((k) => { const i = [...document.querySelectorAll('.kc-vt img')].find((x) => x.src.includes(k)); return i && i.naturalWidth }, 'vidDemoNew')
    await shot(page, 'results-board-1280-light.png')
    const d = await detail(page, GUIDE)
    const box = d.locator('.res-box')
    assert.ok(await d.evaluate((n) => { const t = n.querySelector('.d-tabs .tab'); return t.dataset.tab === 'result' && t.getAttribute('aria-selected') === 'true' && !!n.querySelector('[data-panel="result"] > [data-part="result"]:first-child .res-box') }), '처음 열리는 맨 앞 탭의 첫 칸')
    assert.deepEqual(await box.locator('.res-fixed li').allTextContents(), ['테두리 — 사진에서 딴 선까지 온전히 그린다. 돌릴 때 보이던 틈은 가장자리를 넓혀 줄였다', '깜빡임'])
    assert.deepEqual(await box.locator(':scope > .vthumbs .vcap').allTextContents(), ['윤곽 비교 · 사진', '색 비교 · 사진', '데모 · 드라이브', '구현 설명 · 드라이브'])
    assert.equal(await box.locator('.res-old summary').textContent(), '이전 버전 4개 보기 — 영상 2 · 사진 2')
    assert.ok(!asked.some((x) => /Old/.test(x)), '펼치기 전에는 이전 버전 그림을 받지 않는다')
    assert.match(await d.textContent(), /구글 드라이브 파일은 회사 구글 계정으로 로그인하면 열려요/)
    await page.waitForTimeout(300)
    await shot(page, 'results-detail-1280-light.png')
    await box.locator('.res-old summary').click()
    await box.locator('.res-old .vcard').first().waitFor()
    assert.deepEqual(await box.locator('.res-old .vcap').allTextContents(), ['데모 · 드라이브', '구현 설명 · 드라이브', '경계 전후 · 사진', '모양 · 사진'])
    // 사진은 화면 안에서 크게 · 새것끼리만 넘긴다
    await box.locator('.vcard[data-res="image"]').first().click()
    await page.locator('#picView').waitFor()
    assert.equal(await page.locator('#picView .pv-t').count(), 2)
    await page.keyboard.press('Escape')
    await ctx.close()
  })

  await check('결과물 — 없는 까닭은 카드와 자세히에 그대로 · 이전 버전만 있거나 까닭도 없으면 그렇다고 말함 · 검수 전에는 조용함', async () => {
    const { ctx, page } = await open('none')
    assert.equal(await card(page, LIMIT).locator('[data-kc-res="none"]').textContent(), '결과물 없음 서버 설정만 바뀌어 보여 줄 화면이 없다')
    assert.equal(await thumb(page, LIMIT).count(), 0)
    assert.equal(await card(page, INDEX).locator('[data-kc-res="none"]').count(), 1)
    assert.equal(await thumb(page, INDEX).count(), 0, '이전 버전은 대표가 되지 않는다')
    assert.equal(await page.locator(`.kc[data-key="${KEYS}"] [data-kc-res]`).count(), 0, '구현 중에는 아직 없는 것이 당연하다')
    let d = await detail(page, LIMIT)
    assert.equal(await d.locator('[data-res-none="why"]').textContent(), '결과물 없음 — 서버 설정만 바뀌어 보여 줄 화면이 없다')
    await shot(page, 'results-none-why-1280-light.png')
    await shut(page)
    d = await detail(page, INDEX)
    assert.equal(await d.locator('[data-res-none="empty"]').count(), 1)
    assert.equal(await d.locator('.res-old').getAttribute('data-res-old'), '1')
    await shot(page, 'results-old-only-1280-light.png')
    await shut(page)
    d = await detail(page, KEYS)
    assert.match(await d.locator('.res-box [data-res-none]').getAttribute('data-res-none'), /^early$/, '구현 중에는 「없음」이라 하지 않고 지금 하는 일을')
    await ctx.close()
  })

  await check('결과물 — 문서와 보고서: PDF · 시트 · 폴더는 드라이브로, 연구 보고서는 이 카드의 「문서」로', async () => {
    const { ctx, page } = await open('docs')
    let d = await detail(page, PDF)
    assert.deepEqual(await d.locator('.res-docs a, .res-docs button').evaluateAll((a) => a.map((x) => [x.querySelector('.prov-kind').textContent, x.querySelector('.prov-label').textContent, x.getAttribute('href')])), [
      ['문서', '튜토리얼 · PDF 11쪽', 'https://drive.google.com/file/d/docTutorialPdf000000000000000002/view'],
      ['문서', '비교표', 'https://docs.google.com/spreadsheets/d/docSheetCompare00000000000000003/edit'], ['폴더', '원본 폴더', 'https://drive.google.com/drive/folders/folderSource000000000000000004']])
    await shot(page, 'results-docs-1280-light.png')
    await shut(page)
    const t = thumb(page, SYNC)
    assert.equal(await t.evaluate((n) => n.tagName + ' ' + n.textContent), 'BUTTON 문서 조사 보고서')
    await t.click()
    d = page.locator('#drawer')
    const rep = d.locator('.docs .tab[aria-selected="true"][data-doc="research:20261205-crdt-merge"]')
    await rep.waitFor()
    await d.locator('.docs .tab[data-tab="result"]').click()
    assert.match(await d.locator('.res-lead .md').textContent(), /조건부 가능/, '보고서의 결론이 글로 보인다')
    await d.locator('[data-lead-open]').click()
    await rep.waitFor()
    await ctx.close()
  })

  await check('결과물 — 로그인하지 않아 드라이브 그림을 못 받으면 까닭을 말하고 링크는 그대로', async () => {
    const { ctx, page } = await open('denied', {}, resultsBook(h), { fail: true })
    await card(page, TRASH).scrollIntoViewIfNeeded()
    await page.waitForFunction((k) => { const li = document.querySelector(`.kc[data-key="${k}"]`).closest('li'); return li.querySelector('.kc-vt.pt-broken') }, TRASH)
    assert.equal(await thumb(page, TRASH).locator('.kc-pt-fallback').isVisible(), true)
    const d = await detail(page, TRASH)
    await d.locator('.vcard.res-broken').first().waitFor()
    assert.equal(await d.locator('.vcard.res-broken .res-bad').first().isVisible(), true)
    assert.match(await d.locator('.vcard').first().getAttribute('href'), /^https:\/\/drive\.google\.com\/file\/d\//)
    await shot(page, 'results-denied-1280-light.png')
    await ctx.close()
  })

  await check('결과물 — 옛 시트(칸 없음)면 유튜브만 전처럼 · 옛 수집기로 되돌려 밀린 남의 줄은 버림 · 「없음」이라 말하지 않음', async () => {
    const old = h.toSheet(questionsExample(h.NOW), { contract: '1.44' })
    const a = await open('old', {}, old)
    assert.equal(await thumb(a.page, TRASH).getAttribute('data-kc-video'), 'demoVideo01')
    assert.equal(await a.page.locator('[data-kc-res]').count(), 0)
    await a.ctx.close()
    const b = await open('shift', {}, resultsBook(h, RECORDS, (_, t) => { const c = t.map((r) => r[r.length - 1]); for (let i = 1; i < t.length; i++) t[i][t[i].length - 1] = c[i % (t.length - 1) + 1] }))
    assert.equal(await b.page.locator('[data-kc-res]').count(), 0)
    assert.equal(await b.page.locator('.kc-vt[href*="drive.google.com/file"]').count(), 0)
    await b.ctx.close()
  })

  await check('결과물 — PC 1280 어두운 화면', async () => {
    const { ctx, page } = await open('dark', { colorScheme: 'dark' })
    await card(page, GUIDE).scrollIntoViewIfNeeded()
    await page.waitForTimeout(300)
    await noOverflow(page, 'results-1280-dark')
    await shot(page, 'results-board-1280-dark.png')
    const d = await detail(page, GUIDE)
    await d.locator('.res-old summary').click()
    await page.waitForTimeout(300)
    await shot(page, 'results-detail-1280-dark.png')
    await ctx.close()
  })

  await check('결과물 — 목록 보기의 수', async () => {
    const { ctx, page } = await open('list')
    await page.locator('[data-view="list"]').first().click()
    const row = (k) => page.locator(`#lvList [data-key="${k}"]`).first()
    assert.match(await row(GUIDE).textContent(), /영상 2 · 사진 2/)
    assert.match(await row(LIMIT).textContent(), /결과물 없음/)
    await ctx.close()
  })

  for (const scheme of ['light', 'dark']) {
    await check('결과물 — 휴대폰 390 ' + scheme + ': 카드 · 자세히 · 이전 버전이 넘치지 않음', async () => {
      const { ctx, page } = await open('phone-' + scheme, { ...PHONE, colorScheme: scheme })
      await thumb(page, GUIDE).evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
      await page.waitForTimeout(300)
      const b = await thumb(page, GUIDE).boundingBox()
      assert.ok(b.x >= 0 && b.x + b.width <= 390 && b.height >= 44, JSON.stringify(b))
      await noOverflow(page, 'results-card-' + scheme)
      await shot(page, `results-board-390-${scheme}.png`)
      for (const k of [GUIDE, LIMIT, PDF]) {
        await card(page, k).evaluate((x) => x.scrollIntoView({ block: 'center', inline: 'center' }))
        const d = await detail(page, k)
        if (k === GUIDE) await d.locator('.res-old summary').click()
        await d.locator('.res-box').scrollIntoViewIfNeeded()
        await page.waitForTimeout(300)
        const over = await d.locator('.res-box').evaluate((n) => [...n.querySelectorAll('*')].filter((x) => { const r = x.getBoundingClientRect(); return r.width && r.right > innerWidth + 1 }).length)
        assert.equal(over, 0, k)
        await noOverflow(page, 'results-detail-' + scheme)
        await shot(page, `results-detail-${k.split('/')[1]}-390-${scheme}.png`)
        await page.keyboard.press('Escape'); await page.waitForTimeout(200)
      }
      await ctx.close()
    })
  }
}
