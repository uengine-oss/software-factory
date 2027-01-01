// (v1.26 · 2026-12-25 agent-progress-hook) 카드 · 자세히의 「진행」 — test.mjs 가 끝에서 부른다(같은 가짜 Google · 같은 예시 시트).
//   ONLY='작업 진행' node dashboard/tools/test.mjs --shots <폴더>   로 이 시험만.
// 보는 것: 시트 「작업 진행」 칸 → 카드 「진행」 줄(N분 전 · 시간이 가면 바뀜 · 멈춘 듯 · 시험 통과/실패/끝 코드 모름 · 사진 수) · 영상이 없는 카드의 진행 사진 썸네일
// (드라이브 · 새 탭 · 못 받으면 글로 대신) · 영상 썸네일이 먼저 · 끝난 카드에는 없음 · 자세히 「진행」 칸(마지막 시험 · 첨부 폴더 · 최근 일 · 서브 에이전트) ·
// 목록 보기 · 그 칸이 없는 옛 시트(아무것도 안 보임) · 스냅숏 미리 보기 · 1280(밝게 · 어둡게) · 휴대폰 390(밝게 · 어둡게).
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { planExample, progressExample, progressText, PROGRESS_THUMB } from './example.mjs'

const PHOTO = (id) => `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"><rect width="640" height="360" fill="#e8eef7"/><rect x="40" y="40" width="560" height="56" rx="8" fill="#1b64be"/><rect x="40" y="120" width="260" height="200" rx="8" fill="#fff" stroke="#c9d4e3"/><rect x="340" y="120" width="260" height="200" rx="8" fill="#fff" stroke="#c9d4e3"/><text x="56" y="76" font-family="sans-serif" font-size="22" fill="#fff">sync conflict · ${id.slice(0, 8)}</text></svg>`
const DRIVE_THUMB = /^https:\/\/drive\.google\.com\/thumbnail\?/

export async function progressTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW, browser, problems, tmp, buildScript } = h
  const LIVE = 'notes/offline-sync', STALE = 'notes/share-link-expiry', NONE = 'notes/keyboard-shortcuts'
  const ENDED = 'notes/dark-theme-tokens'
  const data = () => {
    const ex = progressExample(NOW)
    // 끝난 change 에 진행이 남아 있어도(종료 직후) 카드에는 보이지 않는다
    const end = ex.snapshot.changes.find((c) => c.key === ENDED)
    end.progress = { ...ex.snapshot.changes.find((c) => c.key === LIVE).progress }
    return ex
  }
  const card = (page, key) => page.locator(`.kc[data-key="${key}"]`)
  const ptOf = (page, key) => page.locator(`.kb-li:has(> .kc[data-key="${key}"]) > .kc-pt`)
  const routePhoto = (ctx, mode = 'ok') => ctx.route(DRIVE_THUMB, (r) => mode === 'ok'
    ? r.fulfill({ contentType: 'image/svg+xml', body: PHOTO(new URL(r.request().url()).searchParams.get('id')) })
    : r.fulfill({ status: 403, contentType: 'text/html', body: '<p>sign in</p>' }))

  await check('(v1.26) 작업 진행 — 시트 「작업 진행」 칸 → 카드 「진행」 줄 · 멈춘 듯 · 시험 · 진행 사진 썸네일 · 자세히 「진행」 칸 · 끝난 카드에는 없음', async () => {
    const book = toSheet(data())
    const head = book['변경'][0]
    assert.equal(head[head.length - 1], '작업 진행', '약속 1.26 — 맨 뒤에 덧붙인 칸')
    const { ctx, page, st } = await newPage('progress')
    st.book = book
    await routePhoto(ctx)
    await signIn(page)
    await boardReady(page)
    // 방금 움직인 change — 2분 전 · 시험 통과 · 사진 · 영상 6
    const live = card(page, LIVE).locator('.kc-prog')
    assert.equal(await live.getAttribute('data-progress'), 'live')
    assert.equal(await live.locator('.kc-prog-k').textContent(), '진행')
    assert.equal(await live.locator('.kc-prog-when').textContent(), '2분 전')
    assert.equal(await live.locator('[data-stale]').count(), 0)
    assert.equal(await live.locator('[data-test]').getAttribute('data-test'), 'ok')
    assert.equal(await live.locator('[data-test]').textContent(), '시험 통과')
    assert.equal(await live.locator('[data-media]').textContent(), '사진 · 영상 6')  // 열어 본 사진 5 + 영상 1
    assert.match(await live.getAttribute('title'), /마지막 움직임 /)
    // (v1.27) 「지금 하는 일」 글이 카드에 바로 — 마우스를 올리지 않아도, 두 줄까지
    const NOW_TEXT = '두 기기에서 고친 메모가 부딪칠 때 고르는 화면을 휴대폰 너비에서 다시 시험하는 중'
    const now = card(page, LIVE).locator('.kc-now')
    assert.equal(await now.textContent(), '지금 ' + NOW_TEXT)
    assert.equal(await now.isVisible(), true)
    const nb = await now.evaluate((n) => { const cs = getComputedStyle(n); return (n.getBoundingClientRect().height - parseFloat(cs.paddingTop) - parseFloat(cs.borderTopWidth)) / parseFloat(cs.lineHeight) })
    assert.ok(nb > 0.9 && nb < 2.1, '한두 줄: ' + nb)
    assert.equal(await card(page, STALE).locator('.kc-now').textContent(), '멈추기 전 만료일이 지난 링크의 안내 글 고치기')
    // 45분 조용한 구현 중 change — 멈춘 듯 · 시험 실패(끝 코드 1) · 사진 없음
    const stale = card(page, STALE).locator('.kc-prog')
    assert.equal(await stale.getAttribute('data-progress'), 'stale')
    assert.match(await stale.getAttribute('class'), /\bstale\b/)
    assert.equal(await stale.locator('[data-stale]').textContent(), '멈춘 듯')
    assert.equal(await stale.locator('.kc-prog-when').textContent(), '45분 전')
    assert.equal(await stale.locator('[data-test]').textContent(), '시험 실패 1')
    assert.equal(await stale.locator('[data-test]').getAttribute('data-test'), 'bad')
    assert.equal(await stale.locator('[data-media]').count(), 0)
    // (v1.27) 훅 기록이 없는 구현 중 change — 빈칸 대신 마지막 커밋 제목과 때. 끝난 change 는 진행 줄 없음
    assert.equal(await card(page, NONE).locator('.kc-now').textContent(), '마지막 커밋 도움말 창에 단축키 표 넣기')
    assert.equal(await card(page, NONE).locator('.kc-prog').textContent(), '커밋2시간 전')
    assert.equal(await card(page, ENDED).locator('.kc-now').count(), 0)
    assert.equal(await card(page, ENDED).locator('.kc-prog').count(), 0, '끝난 카드에는 진행 줄 없음')
    assert.equal(await ptOf(page, ENDED).count(), 0, '끝난 카드에는 진행 사진 없음')
    // 진행 사진: 영상이 없는 카드 바로 위 — 드라이브 썸네일 · 누르면 화면 안에서 크게(자세히 안 엶)
    const pt = ptOf(page, LIVE)
    assert.equal(await pt.count(), 1)
    assert.equal(await pt.getAttribute('data-kc-progress-thumb'), PROGRESS_THUMB)
    const folder = await pt.getAttribute('href')
    assert.match(folder, /^https:\/\/drive\.google\.com\/drive\/folders\//, '사진이 든 폴더(Q-1229-05)')
    assert.match(await pt.getAttribute('title'), /크게 보기/)
    assert.equal(await pt.getAttribute('target'), '_blank')
    assert.match(await pt.getAttribute('rel'), /noopener/)
    assert.equal(await pt.locator('img').getAttribute('src'), 'https://drive.google.com/thumbnail?id=' + PROGRESS_THUMB + '&sz=w640')
    assert.equal(await pt.locator('img').getAttribute('loading'), 'lazy')
    assert.equal(await pt.locator('.kc-vt-label').textContent(), '진행 사진')
    assert.equal(await pt.locator('.kc-vt-more').textContent(), '사진 · 영상 6')
    await pt.scrollIntoViewIfNeeded()
    await page.waitForFunction((k) => { const i = document.querySelector(`.kb-li:has(> .kc[data-key="${k}"]) > .kc-pt img`); return i && i.complete && i.naturalWidth > 0 }, LIVE)
    assert.equal(await pt.evaluate((a) => a.classList.contains('pt-broken')), false)
    assert.equal(await ptOf(page, STALE).count(), 0, '사진이 없으면 썸네일 없음')
    await hideToast(page)
    await card(page, STALE).scrollIntoViewIfNeeded()
    await shot(page, 'progress-board-1280-light.png')
    const pages = ctx.pages().length
    await pt.click()
    await page.waitForFunction(() => (window.__cb.pics.state() || {}).show === 'full')
    assert.equal(await page.locator('#picView [data-pv="folder"]').getAttribute('href'), 'https://drive.google.com/drive/folders/FOLDERexample01', '다른 사진이 든 폴더는 보기 안에서(Q-1229-05)')
    assert.equal(await page.locator('#picView .pv-strip').isVisible(), false, '한 장이면 작은 그림 줄이 없음')
    await page.keyboard.press('Escape')
    assert.equal(ctx.pages().length, pages)
    assert.equal(await page.locator('#drawer').isVisible(), false, '썸네일을 눌러도 자세히는 안 열림')
    // 시간이 가면 「N분 전」이 그 자리에서 바뀐다(칸 값은 시각이라 시트를 다시 쓰지 않아도)
    await page.clock.fastForward(3 * 60000)
    await page.waitForFunction((k) => document.querySelector(`.kc[data-key="${k}"] .kc-prog-when`)?.textContent === '5분 전', LIVE)
    // 자세히 「진행」 칸
    await card(page, LIVE).click()
    await page.locator('#drawer .detail').waitFor()
    const box = page.locator(`#drawer .pg-box[data-pg-box="${LIVE}"]`)
    await box.waitFor()
    assert.match(await page.locator('#drawer .sec-title', { hasText: '작업 진행' }).first().textContent(), /^작업 진행훅과 에이전트 보고 · 1분마다$/)
    const kv = await box.locator('.pg-kv').evaluate((dl) => [...dl.querySelectorAll('dt')].map((d) => [d.textContent, d.nextElementSibling.textContent]))
    assert.deepEqual(kv.map((x) => x[0]), ['지금 하는 일', '마지막 움직임', '마지막 커밋', '할 일 체크', '마지막 시험', '사진 · 영상'])
    assert.equal(kv[0][1], NOW_TEXT + 'general-purpose · 5분 전')
    assert.match(kv[1][1], /^5분 전 · /)
    assert.match(kv[2][1], /^오프라인 맞추기 · 충돌 화면 시험 · /)
    assert.equal(kv[3][1], '5 / 8')
    assert.match(kv[4][1], /^npx playwright test 통과 · /)
    assert.match(kv[5][1], /^6개 · 드라이브에 4장 · 첨부 폴더 열기$/)
    assert.equal(await box.locator('a.lnk', { hasText: '첨부 폴더 열기' }).getAttribute('href'), 'https://drive.google.com/drive/folders/FOLDERexample01')
    const early = page.locator('#drawer [data-panel="mid"] .pg-box') // 진행 사진은 「중간 결과」 탭의 맨 앞에(card-detail-outputs-first)
    assert.equal(await early.locator('.pg-thumb').getAttribute('href'), 'https://drive.google.com/file/d/' + PROGRESS_THUMB + '/view')
    assert.equal(await early.locator('.pg-thumb-cap').textContent(), 'e2e/results/sync-conflict-1280.png')
    const recent = await box.locator('.pg-recent li').evaluateAll((n) => n.map((li) => [li.querySelector('.pg-when').textContent, li.querySelector('.pg-agent')?.textContent || '', li.querySelector('.pg-text').textContent]))
    assert.deepEqual(recent, [
      ['20:58', 'general-purpose', NOW_TEXT],
      ['20:58', '', '커밋 「오프라인 맞추기 · 충돌 화면 시험」'],
      ['20:57', 'general-purpose', '시험 npx playwright test · 통과'],
      ['20:56', 'general-purpose', '사진 봄 e2e/results/sync-conflict-1280.png'],
      ['20:54', 'general-purpose', '고침 src/sync/merge-view.tsx'],
      ['20:51', '', '설명 없는 명령 12번(cat 5 · sed 4 · grep 3)'],
    ])
    assert.match(await box.locator('.pg-note').textContent(), /명령 전체 · 파일 내용은 남기지 않음/)
    await box.scrollIntoViewIfNeeded()
    await page.locator('#drawer .sec-title', { hasText: '작업 진행' }).first().evaluate((n) => n.scrollIntoView({ block: 'start' }))
    await page.waitForTimeout(500)
    await shot(page, 'progress-detail-1280-light.png')
    await page.keyboard.press('Escape')
    await page.locator('#drawer').waitFor({ state: 'hidden' })
    // 멈춘 듯한 change 의 자세히 — 멈춘 듯 배지 · 실패한 시험 · 사진 칸 · 썸네일 없음
    await card(page, STALE).click()
    const sbox = page.locator(`#drawer .pg-box[data-pg-box="${STALE}"]`)
    await sbox.waitFor()
    assert.equal(await sbox.locator('.pg-stale').textContent(), '멈춘 듯 — 30분 넘게 움직임 없음')
    assert.equal(await sbox.locator('[data-test]').textContent(), '실패(끝 코드 1)')
    assert.equal(await sbox.locator('.pg-thumb').count(), 0)
    assert.equal(await sbox.locator('dt', { hasText: '사진 · 영상' }).count(), 0)
    await page.keyboard.press('Escape')
    // 훅 기록이 없는 change 의 자세히 — 「진행 기록 없음」 · 아는 것
    await card(page, NONE).click()
    const nbox = page.locator(`#drawer .pg-box[data-pg-box="${NONE}"]`)
    await nbox.waitFor()
    assert.match(await nbox.locator('.pg-kv').textContent(), /^마지막 움직임진행 기록 없음마지막 커밋도움말 창에 단축키 표 넣기 · .*할 일 체크2 \/ 6$/)
    assert.equal(await nbox.locator('.pg-recent').count(), 0)
    assert.match(await nbox.locator('.pg-note').textContent(), /훅이 남긴 기록이 아직 없어요/)
    await page.keyboard.press('Escape')
    // 목록 보기 — 「마지막 움직임 N분 전」 · 멈춘 듯
    await page.locator('#viewSeg [data-view="list"]').click()
    await page.locator('.lv-card').first().waitFor()
    assert.equal(await page.locator(`.lv-card[data-key="${LIVE}"] .lv-prog`).textContent(), '마지막 움직임 5분 전')
    assert.equal(await page.locator(`.lv-card[data-key="${STALE}"] .lv-prog.stale`).textContent(), '멈춘 듯 · 마지막 움직임 48분 전')
    assert.equal(await page.locator(`.lv-card[data-key="${ENDED}"] .lv-prog`).count(), 0)
    assert.equal(await page.locator(`.lv-card[data-key="${LIVE}"] .lv-now`).textContent(), '지금 ' + NOW_TEXT)
    await noOverflow(page, 'progress-1280')
    await ctx.close()
  })

  await check('(v1.26) 작업 진행 — 진행 사진을 못 받으면(회사 계정 밖) 글로 대신 · 영상 썸네일이 먼저 · 이상한 값은 그리지 않음', async () => {
    const ex = data()
    const live = ex.snapshot.changes.find((c) => c.key === LIVE)
    const trash = ex.snapshot.changes.find((c) => c.key === 'notes/add-trash-bin') // 영상 2편
    // `시험 | tail -3` 처럼 훅이 시험의 끝 코드를 못 정한 change — 회색 「끝 코드 모름」(통과로 보이지 않음)
    trash.progress = { ...live.progress, test: { at: live.progress.test.at, cmd: 'python3 -m unittest', exit: null, state: '끝 코드 모름', ok: false } }
    // 셀이 깨졌거나 남이 고친 칸: 썸네일 id 가 이상 · 드라이브가 아닌 주소 → 썸네일 · 링크를 그리지 않음(진행 줄은 그대로)
    const odd = ex.snapshot.changes.find((c) => c.key === STALE)
    const book = toSheet(ex)
    const col = book['변경'][0].indexOf('작업 진행'), row = book['변경'].find((r) => r[0] === STALE)
    row[col] = progressText(odd.progress) + '\n드라이브 https://evil.example/x\n썸네일 "><img>'
    const { ctx, page, st } = await newPage('progress-broken')
    st.book = book
    await routePhoto(ctx, 'fail')
    await signIn(page)
    await boardReady(page)
    const pt = ptOf(page, LIVE)
    await pt.scrollIntoViewIfNeeded()
    await page.waitForFunction((k) => document.querySelector(`.kb-li:has(> .kc[data-key="${k}"]) > .kc-pt`)?.classList.contains('pt-broken'), LIVE)
    assert.equal(await pt.locator('.kc-pt-fallback').isVisible(), true)
    assert.equal(await pt.locator('.kc-pt-fallback').textContent(), '못 불러왔어요. 눌러 보세요')
    assert.equal(await pt.getAttribute('href'), 'https://drive.google.com/drive/folders/FOLDERexample01', '링크는 그대로')
    // 영상이 있는 카드는 영상 썸네일만(진행 사진은 자세히에서)
    const vt = page.locator('.kb-li:has(> .kc[data-key="notes/add-trash-bin"]) > .kc-vt')
    assert.equal(await vt.count(), 1)
    assert.equal(await vt.getAttribute('data-kc-video'), 'demoVideo01')
    assert.equal(await ptOf(page, 'notes/add-trash-bin').count(), 0)
    // (v1.27) 결과를 모르는 시험은 카드에 알약을 두지 않고 자세히에만 회색으로
    assert.equal(await card(page, 'notes/add-trash-bin').locator('.kc-prog [data-test]').count(), 0)
    await card(page, 'notes/add-trash-bin').click()
    const unk = page.locator('#drawer .pg-box [data-test]')
    await unk.waitFor()
    assert.equal(await unk.getAttribute('data-test'), 'wait')
    assert.equal(await unk.textContent(), '끝 코드 모름')
    assert.match(await unk.getAttribute('class'), /\bpg-unk\b/)
    // 회색 — 바탕이 기본 알약(--surface-3)과 같고 파랑(「기다림」 .wait)이 아님
    const [unkBg, baseBg, waitBg] = await page.evaluate(() => {
      const mk = (c) => { const s = document.createElement('span'); s.className = c; document.body.appendChild(s); const v = getComputedStyle(s).backgroundColor; s.remove(); return v }
      return [getComputedStyle(document.querySelector('#drawer .pg-box [data-test]')).backgroundColor, mk('pill'), mk('pill wait')]
    })
    assert.equal(unkBg, baseBg)
    assert.notEqual(unkBg, waitBg)
    await page.keyboard.press('Escape')
    await page.locator('#drawer').waitFor({ state: 'hidden' })
    // 이상한 값은 그리지 않음
    assert.equal(await card(page, STALE).locator('.kc-prog').count(), 1)
    assert.equal(await ptOf(page, STALE).count(), 0)
    await card(page, STALE).click()
    const sbox = page.locator(`#drawer .pg-box[data-pg-box="${STALE}"]`)
    await sbox.waitFor()
    assert.equal(await sbox.locator('a[href*="evil"]').count(), 0)
    assert.equal(await sbox.locator('img').count(), 0)
    await page.keyboard.press('Escape')
    await hideToast(page)
    await shot(page, 'progress-thumb-broken-1280-light.png')
    await ctx.close()
  })

  await check('(v1.26) 작업 진행 — 「작업 진행」 칸이 없는 옛 시트(약속 1.25)는 진행 줄 · 칸 없이 그대로', async () => {
    const { ctx, page, st } = await newPage('progress-old')
    const ex = data()
    for (const c of ex.snapshot.changes) delete c.progress
    st.book = toSheet(ex)
    assert.equal(st.book['변경'][0].includes('작업 진행'), false)
    await signIn(page)
    await boardReady(page)
    assert.equal(await page.locator('.kc-prog').count(), 0)
    assert.equal(await page.locator('.kc-pt').count(), 0)
    await card(page, LIVE).click()
    await page.locator('#drawer .detail').waitFor()
    assert.equal(await page.locator('#drawer .pg-box').count(), 0)
    await ctx.close()
  })

  await check('(v1.27) 작업 진행 — 옛 수집기의 칸(지금 하는 일 줄 없음)도 읽음 · 기록도 커밋도 없으면 「진행 기록 없음」 · 검수 대기의 옛 일은 「지금」이라 하지 않음', async () => {
    const ex = data()
    const book = toSheet(ex)
    const col = book['변경'][0].indexOf('작업 진행'), row = (k) => book['변경'].find((r) => r[0] === k)
    row(LIVE)[col] = '마지막 움직임 2026-12-05 20:58\n시험 node --test · 끝 코드 모름 · 2026-12-05 20:57\n- 20:58 실행 cat · 배경\n- 20:57 [general-purpose] 실행 mkdir · 끝 0'
    row(NONE)[col] = '진행 기록 없음'
    row(STALE)[col] = '마지막 움직임 2026-12-05 20:58' // 읽기 · 찾기만 함
    const review = ex.snapshot.changes.find((c) => c.stage === '검수 대기').key
    row(review)[col] = '마지막 움직임 2026-12-04 10:00\n지금 하는 일 2026-12-04 10:00 · 영상 올리기\n- 10:00 영상 올리기'
    const { ctx, page, st } = await newPage('progress-v126')
    st.book = book
    await routePhoto(ctx)
    await signIn(page)
    await boardReady(page)
    assert.equal(await card(page, LIVE).locator('.kc-now').textContent(), '최근 실행 cat · 배경')
    assert.equal(await card(page, LIVE).locator('[data-test]').count(), 0, '결과를 모르는 시험 알약 없음')
    assert.equal(await card(page, NONE).locator('.kc-now').textContent(), '진행 기록 없음')
    assert.equal(await card(page, NONE).locator('.kc-prog').count(), 0)
    assert.equal(await card(page, STALE).locator('.kc-now').textContent(), '최근 파일을 읽고 찾기만 했어요', '기록이 있으면 「진행 기록 없음」이라 하지 않음')
    assert.equal(await card(page, review).locator('.kc-now').count(), 0)
    assert.equal(await card(page, review).locator('.kc-prog').count(), 1)
    await ctx.close()
  })

  await check('(v1.27) 열어 둔 탭 — 새 판이 올라오면 「새로 고침」 띠 · 숨은 탭은 스스로 한 번 · 쓰던 글이 있으면 기다림 · 스크립트 주소에 판 번호', async () => {
    const { ctx, page } = await newPage('new-build', {}, {}, 'window.CB_BUILD_MS = 60000; Object.defineProperty(document, "hidden", { get: () => !!window.__hide, configurable: true })')
    let build = null
    await ctx.route('**/factory/version.json*', (r) => (build ? r.fulfill({ json: { build } }) : r.fallback()))
    let opened = 0
    page.on('domcontentloaded', () => { opened++ })
    await signIn(page)
    await boardReady(page)
    const mine = await page.evaluate(() => window.CB_CONFIG.build)
    assert.match(mine, /^[0-9a-f]{12}$/)
    assert.deepEqual(await page.evaluate(() => [...document.scripts].map((s) => s.getAttribute('src')).filter((s) => /^(app|sheets)\.js/.test(s || ''))), ['sheets.js?v=' + mine, 'app.js?v=' + mine])
    const bar = page.locator('#updateBar')
    const seen = () => page.waitForResponse(/version\.json/)
    let w = seen(); await page.clock.fastForward(61000); await w
    assert.equal(await bar.isVisible(), false, '같은 판이면 아무 일 없음')
    build = 'feedfeedfeed'
    w = seen(); await page.clock.fastForward(61000); await w
    await bar.waitFor()
    assert.match(await bar.textContent(), /새 판으로 바뀌었어요/)
    assert.equal(opened, 1, '보고 있는 탭은 스스로 새로 고치지 않음')
    // 숨은 탭이라도 적거나 붙인 것이 있으면(닫은 서랍의 것도) 그대로 — 첨부 · 요청 서랍을 연 적 · 적은 글
    const hide = (js) => page.evaluate(`(() => { ${js}; window.__hide = true; document.dispatchEvent(new Event('visibilitychange')) })()`)
    for (const [on, off] of [
      ["window.__cb.nr.files.push({ name: 'a.txt' })", 'window.__cb.nr.files.length = 0'],
      ['window.__cb.openNew(); document.querySelector("[data-nr-close]").click()', 'window.__cb.state.touched = false'],
      ["const t = document.createElement('textarea'); document.body.appendChild(t); t.dispatchEvent(new Event('input', { bubbles: true })); t.remove()", 'window.__cb.state.touched = false'],
    ]) {
      await hide(on)
      await page.waitForTimeout(200)
      assert.equal(opened, 1, on)
      await page.evaluate(off + '; window.__hide = false')
    }
    await Promise.all([page.waitForEvent('domcontentloaded'), hide('')])
    await boardReady(page)
    assert.equal(opened, 2, '로그인은 그대로 이어짐')
    // 여전히 옛 페이지가 오면(CDN) 되풀이하지 않고 띠만
    w = seen(); await page.clock.fastForward(61000); await w
    await bar.waitFor()
    await page.evaluate(() => { window.__hide = true; document.dispatchEvent(new Event('visibilitychange')) })
    await page.waitForTimeout(200)
    assert.equal(opened, 2)
    await page.evaluate(() => { window.__hide = false })
    await Promise.all([page.waitForEvent('domcontentloaded'), page.locator('#updateBtn').click()])
    assert.equal(opened, 3)
    await ctx.close()
  })

  await check('(v1.26) 작업 진행 — 스냅숏 미리 보기(진행은 객체 그대로) · 카드 · 자세히', async () => {
    const ex = data()
    const snapFile = path.join(tmp, 'snapshot-progress.json')
    fs.writeFileSync(snapFile, JSON.stringify(ex.snapshot))
    const PV = path.join(tmp, 'preview-progress')
    execFileSync('node', [buildScript, PV, '--preview', snapFile], { stdio: 'pipe' })
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, locale: 'ko-KR' })
    await routePhoto(ctx)
    const page = await ctx.newPage()
    page.on('pageerror', (e) => problems.push(`[preview-progress] pageerror: ${e.message}`))
    await page.clock.install({ time: NOW })
    await page.goto('file://' + path.join(PV, 'index.html'))
    await page.locator('.kb-col').first().waitFor()
    assert.equal(await card(page, LIVE).locator('.kc-prog-when').textContent(), '2분 전')
    assert.equal(await card(page, STALE).locator('[data-stale]').textContent(), '멈춘 듯')
    assert.equal(await ptOf(page, LIVE).getAttribute('data-kc-progress-thumb'), PROGRESS_THUMB)
    await card(page, LIVE).click()
    await page.locator('#drawer .tab', { hasText: '중간 결과' }).click()
    const box = page.locator(`#drawer .pg-box[data-pg-box="${LIVE}"]`)
    await box.waitFor()
    assert.equal(await box.locator('.pg-recent li').count(), 6)
    assert.equal(await box.locator('.pg-recent li .pg-agent').count(), 4)
    assert.match(await box.locator('.pg-recent li .pg-text').first().textContent(), /^두 기기에서 /)
    await ctx.close()
  })

  await check('(v1.26) 작업 진행 — 1280 어둡게 · 휴대폰 390 밝게 · 어둡게(넘침 없음 · 진행 줄 · 썸네일 · 자세히)', async () => {
    for (const [tag, opt] of [
      ['1280-dark', { colorScheme: 'dark' }],
      ['390-light', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light' }],
      ['390-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }],
    ]) {
      const { ctx, page, st } = await newPage('progress-' + tag, opt)
      st.book = toSheet(data())
      await routePhoto(ctx)
      await signIn(page)
      await boardReady(page)
      const live = card(page, LIVE)
      await live.scrollIntoViewIfNeeded()
      assert.equal(await live.locator('.kc-prog-when').textContent(), '2분 전', tag)
      // 진행 줄이 카드 폭 안에 있다(줄바꿈은 되어도 넘치지 않음)
      const fit = await live.evaluate((k) => { const p = k.querySelector('.kc-prog').getBoundingClientRect(), b = k.getBoundingClientRect(); return p.left >= b.left - 0.5 && p.right <= b.right + 0.5 })
      assert.ok(fit, tag + ': 진행 줄이 카드 안에')
      const pt = ptOf(page, LIVE)
      await pt.scrollIntoViewIfNeeded()
      await page.waitForFunction((k) => { const i = document.querySelector(`.kb-li:has(> .kc[data-key="${k}"]) > .kc-pt img`); return i && i.complete && i.naturalWidth > 0 }, LIVE)
      await hideToast(page)
      await pt.evaluate((n) => n.scrollIntoView({ block: 'start' }))
      await shot(page, `progress-board-${tag}.png`)
      if (opt.isMobile) await live.tap(); else await live.click()
      const box = page.locator(`#drawer .pg-box[data-pg-box="${LIVE}"]`)
      await box.waitFor()
      await page.locator('#drawer .sec-title', { hasText: '작업 진행' }).first().evaluate((n) => n.scrollIntoView({ block: 'start' }))
      await page.waitForTimeout(500) // 서랍이 다 밀려 들어온 뒤에 찍는다
      await shot(page, `progress-detail-${tag}.png`)
      await noOverflow(page, 'progress-' + tag)
      await ctx.close()
    }
  })

  // (v1.28 progress-plan-reports) 계획 — 카드에 지금 계획 · 그 뒤 바뀐 것과 까닭 · 보고 없음, 자세히에 바뀌어 온 차례
  await check('(v1.28) 계획 — 카드의 계획 · 방향 바꿈 · 막힘 · 「계획 보고 없음」 · 자세히의 차례와 까닭 · 목록 · 시트 칸 = 스냅숏', async () => {
    const ex = planExample(NOW)
    const { ctx, page, st } = await newPage('plan')
    st.book = toSheet(ex)
    await routePhoto(ctx)
    await signIn(page)
    await boardReady(page)
    const lines = (k) => card(page, k).locator('.kc-plan').evaluateAll((n) => n.map((x) => [x.getAttribute('data-plan'), x.textContent]))
    assert.deepEqual(await lines(LIVE), [
      ['plan', '계획 두 기기의 고친 글을 문단 단위로 합치고, 같은 문단이 부딪치면 고르는 화면을 띄운다. 합치기 → 화면 → 시험 차례'],
      ['change', '방향 바꿈 35분 전 부딪친 문단은 화면을 띄우지 않고 둘 다 남긴 뒤 표시만 한다 — 고르는 화면이 뜨는 동안 다른 기기의 저장이 막혔다']])
    assert.deepEqual((await lines(STALE)).map((x) => x[0]), ['plan', 'blocked'])
    assert.match((await lines(STALE))[1][1], /^막힘 46분 전 만료 시각 시험이 실패한다 — 시험 서버의 시계가/)
    assert.deepEqual(await lines(NONE), [['missing', '계획 보고 없음 2시간 전부터 일하는 중 · 남은 할 일 4개 — 단축키 표 · 겹치는 키 알림 외 2개']])
    // 계획이 「지금」 위에 있다
    const order = await card(page, LIVE).evaluate((k) => [...k.children].map((n) => n.className.split(' ')[0]).filter((c) => /^kc-(plan|now|prog)$/.test(c)))
    assert.deepEqual(order, ['kc-plan', 'kc-plan', 'kc-now', 'kc-prog'])
    await hideToast(page)
    await card(page, LIVE).evaluate((n) => n.scrollIntoView({ block: 'start' }))
    await shot(page, 'plan-board-1280-light.png')
    await page.clock.fastForward(3 * 60000)
    await page.waitForFunction((k) => document.querySelector(`.kc[data-key="${k}"] .pl-when`)?.textContent === ' 38분 전', LIVE)
    const read = async () => {
      await card(page, LIVE).click()
      const box = page.locator('#drawer .pg-plan')
      await box.waitFor()
      const got = await box.evaluate((b) => ({ now: b.querySelector('.pl-now').textContent, left: b.querySelector('.pl-left').textContent, turn: b.querySelector('.pl-turn').textContent,
        hist: [...b.querySelectorAll('.pl-hist li')].map((li) => [li.dataset.planKind, li.querySelector('.pg-when').textContent, li.querySelector('.pg-text').textContent, li.querySelector('.pl-why')?.textContent || '']) }))
      return got
    }
    const sheet = await read()
    assert.match(sheet.now, /^계획 두 기기의/)
    assert.equal(sheet.turn, '방향 바꿈 38분 전 부딪친 문단은 화면을 띄우지 않고 둘 다 남긴 뒤 표시만 한다 — 고르는 화면이 뜨는 동안 다른 기기의 저장이 막혔다', '바뀐 계획을 그대로 「계획」으로만 두지 않는다')
    assert.equal(sheet.left, '남은 할 일 3개 — 휴대폰 너비 시험 · 도움말 고치기 외 1개 · tasks.md 5/8 마침')
    assert.deepEqual(sheet.hist.map((x) => x[0]), ['plan', 'doc', 'change', 'doc'], '이른 것부터')
    assert.deepEqual(sheet.hist[2], ['change', '12-05 20:25', '부딪친 문단은 화면을 띄우지 않고 둘 다 남긴 뒤 표시만 한다', '까닭 — 고르는 화면이 뜨는 동안 다른 기기의 저장이 막혔다'])
    await page.keyboard.press('Escape')
    await page.locator('#drawer').waitFor({ state: 'hidden' })
    // 보고가 빠진 change 의 자세히 — 계획이 없다는 뜻이 아니라고 말한다
    await card(page, NONE).click()
    assert.match(await page.locator('#drawer .pl-none.missing').textContent(), /^계획 보고 없음 — .*첫 움직임 2시간 전\)\. 계획이 없다는 뜻이 아니라 보고가 빠진 것이에요\.$/)
    await page.keyboard.press('Escape')
    await page.locator('#viewSeg [data-view="list"]').click()
    assert.equal(await page.locator(`.lv-card[data-key="${LIVE}"] .lv-plan`).count(), 2)
    assert.equal(await page.locator(`.lv-card[data-key="${LIVE}"] .lv-plan`).nth(1).evaluate((n) => getComputedStyle(n).webkitLineClamp), '3')
    await noOverflow(page, 'plan-1280')
    await ctx.close()
  })

  await check('(v1.28) 계획 — 구현 중이 아니면 카드에 없음(자세히에는 차례) · 방금 시작 · 까닭 속 구분점 · 모르는 갈래는 건너뜀 · 글은 글자로', async () => {
    const ex = planExample(NOW)
    const book = toSheet(ex)
    const col = book['변경'][0].indexOf('작업 진행'), row = (k) => book['변경'].find((r) => r[0] === k)
    const review = ex.snapshot.changes.find((c) => c.stage === '검수 대기').key
    row(review)[col] = '마지막 움직임 2026-12-05 20:58\n계획 2026-12-05 20:00 · 가\n계획이 바뀌어 온 차례 · 앞의 2개 줄임\n* 2026-12-05 20:00 · 계획 · 가'
    row(NONE)[col] = '마지막 움직임 2026-12-05 20:58\n계획 보고 전 · 첫 움직임 2026-12-05 20:50'
    row(LIVE)[col] = '마지막 움직임 2026-12-05 20:58\n방향 바꿈 2026-12-05 20:30 · 서버 먼저\n까닭 자료 꼴이 없음'
    row(STALE)[col] = '마지막 움직임 2026-12-05 20:58\n계획 2026-12-05 20:00 · <img src=x onerror=alert(1)>\n그 뒤 2026-12-05 20:30 · 막힘 · 나 · 다\n까닭 라 · 까닭: 마\n계획이 바뀌어 온 차례\n* 2026-12-05 20:05 · 계획 · 처음\n* 2026-12-05 20:10 · 새 갈래 · 모름\n까닭 모르는 갈래의 까닭\n* 2026-12-05 20:30 · 막힘 · [1단계] 나 · 다\n까닭 라 · 까닭: 마'
    book['변경'].push(row(LIVE).map((x, i) => (i === 0 ? LIVE + '-2' : x)))
    row(LIVE + '-2')[col] = '마지막 움직임 2026-12-05 20:58\n계획 2026-12-05 20:00 · 표 파일 하나로 내보낸다\n그 뒤 2026-12-05 20:40 · 막힘 · 휴대폰 확인을 못 함\n까닭 연결 안 됨\n계획이 바뀌어 온 차례\n* 2026-12-05 19:50 · 방향 바꿈 · 앞 계획 때 것\n까닭 ㄱ\n* 2026-12-05 20:00 · 계획 · 표 파일 하나로 내보낸다\n* 2026-12-05 20:20 · 방향 바꿈 · 폴더로 내보낸다\n까닭 사진이 생김\n* 2026-12-05 20:40 · 막힘 · 휴대폰 확인을 못 함\n까닭 연결 안 됨'
    const { ctx, page, st } = await newPage('plan-odd')
    st.book = book
    await routePhoto(ctx)
    await signIn(page)
    await boardReady(page)
    assert.equal(await card(page, review).locator('.kc-plan').count(), 0)
    assert.equal(await card(page, NONE).locator('.kc-plan').textContent(), '계획 보고 전 ')
    assert.deepEqual(await card(page, LIVE).locator('.kc-plan').evaluateAll((n) => n.map((x) => [x.dataset.plan, x.textContent])), [['change', '방향 바꿈 서버 먼저 — 자료 꼴이 없음']], '계획 없이 방향 바꿈만 — 「계획」이라 하지 않고 까닭도 보인다')
    assert.equal(await card(page, STALE).locator('.kc-plan').first().textContent(), '계획 <img src=x onerror=alert(1)>')
    assert.equal(await card(page, STALE).locator('.pl-blocked').textContent(), '막힘 30분 전 나 · 다 — 라 · 까닭: 마')
    await card(page, STALE).click()
    assert.deepEqual(await page.locator('#drawer .pl-hist li').evaluateAll((n) => n.map((li) => li.querySelector('.pg-text').textContent)), ['처음', '[1단계] 나 · 다'], '글 앞의 대괄호도 글이다')
    assert.deepEqual(await page.locator('#drawer .pl-hist .pl-why').allTextContents(), ['까닭 — 라 · 까닭: 마'], '모르는 갈래의 까닭은 앞 줄에 붙지 않는다')
    await page.keyboard.press('Escape')
    assert.deepEqual(await card(page, LIVE + '-2').locator('.kc-plan').allTextContents(), ['계획 (그 뒤 방향 1번 바꿈) 표 파일 하나로 내보낸다', '막힘 20분 전 휴대폰 확인을 못 함 — 연결 안 됨'], '막힘에 밀린 방향 바꿈도 계획 줄이 알린다')
    await card(page, LIVE).click()
    assert.equal(await page.locator('#drawer .pl-now').textContent(), '방향 바꿈 서버 먼저 — 자료 꼴이 없음')
    await page.keyboard.press('Escape')
    await card(page, review).click()
    assert.match(await page.locator('#drawer .pl-h').textContent(), /앞의 2개 줄임$/)
    await ctx.close()
  })

  await check('(v1.28) 계획 — 1280 어둡게 · 휴대폰 390 밝게 · 어둡게(넘침 없음) · 스냅숏 미리 보기도 같은 글', async () => {
    for (const [tag, opt] of [
      ['1280-light', { colorScheme: 'light' }], ['1280-dark', { colorScheme: 'dark' }],
      ['390-light', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light' }],
      ['390-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }],
    ]) {
      const { ctx, page, st } = await newPage('plan-' + tag, opt)
      st.book = toSheet(planExample(NOW))
      await routePhoto(ctx)
      await signIn(page)
      await boardReady(page)
      const c = card(page, opt.isMobile ? LIVE : STALE)
      await hideToast(page)
      await c.evaluate((n) => n.scrollIntoView({ block: 'center' }))
      const h = await c.locator('.kc-plan').evaluateAll((n) => n.map((x) => { const cs = getComputedStyle(x); return (x.getBoundingClientRect().height - parseFloat(cs.paddingTop) - parseFloat(cs.borderTopWidth)) / parseFloat(cs.lineHeight) }))
      assert.ok(h[0] < 2.1 && h[1] < 3.1, tag + ' 줄 수 ' + h)
      if (tag !== '1280-light') await shot(page, `plan-board-${tag}.png`)
      if (opt.isMobile) await card(page, LIVE).tap(); else await card(page, LIVE).click()
      await page.locator('#drawer .pg-plan').waitFor()
      await page.locator('#drawer .sec-title', { hasText: '작업 진행' }).first().evaluate((n) => n.scrollIntoView({ block: 'start' }))
      await page.waitForTimeout(500)
      await shot(page, `plan-detail-${tag}.png`)
      await noOverflow(page, 'plan-' + tag)
      await ctx.close()
    }
    const snapFile = path.join(tmp, 'snapshot-plan.json'), PV = path.join(tmp, 'preview-plan')
    fs.writeFileSync(snapFile, JSON.stringify(planExample(NOW).snapshot))
    execFileSync('node', [buildScript, PV, '--preview', snapFile], { stdio: 'pipe' })
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, locale: 'ko-KR' })
    await routePhoto(ctx)
    const page = await ctx.newPage()
    page.on('pageerror', (e) => problems.push(`[preview-plan] pageerror: ${e.message}`))
    await page.clock.install({ time: NOW })
    await page.goto('file://' + path.join(PV, 'index.html'))
    await page.locator('.kb-col').first().waitFor()
    assert.match(await card(page, LIVE).locator('.pl-change').textContent(), /^방향 바꿈 35분 전 부딪친 문단은 .* — 고르는 화면이/)
    await card(page, LIVE).click()
    assert.equal(await page.locator('#drawer .pl-hist li').count(), 4)
    await ctx.close()
  })
}
