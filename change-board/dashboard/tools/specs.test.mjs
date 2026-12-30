// (v1.42 spec-first-trace-to-code) 「스펙」 칸 — test.mjs 가 끝에서 부른다(같은 가짜 Google). 저장소 · 스펙 · 코드 모두 지어낸 예시(notes · book).
//   ONLY='v1.42' node dashboard/tools/test.mjs --shots <폴더>
// 보는 것: 탭의 차례, 업무 묶음 → 스펙 → 요구 → 시나리오 → 코드 · 시험, 이음의 종류(적힘 · AI 추정 · 같은 change 만 · 못 찾음), 거꾸로(함수 · 원칙 → 스펙), 옛 주소,
// 묶음 · 이음이 아직 없는 자료, 뒤로 · 새로 고침, 휴대폰 · 어둡게.
import assert from 'node:assert/strict'
import { constitutionExample } from './example.mjs'
import { memo, index, pack } from './atlas.test.mjs'

const P = (id) => 'openspec/specs/' + id + '/spec.md'
const BODY = ['# 메모 나누기', '', '## Requirements', '', '### Requirement: 링크로 나눈다', '시스템은 링크를 만들어야 한다(SHALL).', '', '#### Scenario: E-SHR-1 링크를 만든다', '- **WHEN** 「나누기」를 누르면', '- **THEN** 링크가 생긴다', '',
  '#### Scenario: E-SHR-2 두 번 눌러도 하나', '- **WHEN** 두 번 누르면', '- **THEN** 링크는 하나다', '', '### Requirement: 링크를 끊는다', '시스템은 끊은 링크를 열지 않아야 한다(SHALL).', '', '#### Scenario: 끊은 링크', '- **WHEN** 열면', '- **THEN** 닫혔다고 보인다', '',
  '### Requirement: 만료를 고른다', '시스템은 만료를 고르게 해야 한다(SHALL).', '<img src=x onerror="window.__xss=1">', '']
const share = 'server/lib/share.js', store = 'server/lib/store.js'

export function specFiles() {
  const f = memo(), s = (id, t, d, at) => ({ k: 'OpenSpec', id, p: P(id), t, d, r: 1, at, f: 'spec-' + id })
  f.specs = { repo: 'notes', specs: [s('note-share', '메모 나누기', '메모를 링크로 나눈다.', '2026-12-04T10:00:00+09:00'), s('note-list', '메모 목록', '메모를 모아 보인다.', '2026-12-02T10:00:00+09:00'), s('misc', 'misc', '', '2026-12-01T10:00:00+09:00')] }
  f['spec-note-share'] = { path: P('note-share'), body: BODY.join('\n') }
  f['spec-note-list'] = { path: P('note-list'), body: '# 메모 목록\n\n### Requirement: 목록을 본다\n시스템은 목록을 보여야 한다(SHALL).\n\n### Requirement: 색으로 찾는다\n시스템은 색으로 찾게 해야 한다(SHALL).\n' }
  f['spec-misc'] = { path: P('misc'), body: '# misc\n\n적어 둔 글.' }
  f.trace = { v: 1, repo: 'notes', commit: f.core.commit,
    code: [[share, 'shareNote', 5, 'f', 0], ['tests/share.test.js', 'E-SHR-1 링크를 만든다', 3, 't', 1], [store, 'putNote', 12, 'f', 0], [store, 'getNotes', 40, 'f', 0], ['tests/store.test.js', '메모를 넣는다', 8, 't', 1]],
    changes: [['share-link', '2026-12-04', 'archived', 5, [[2, 20, 0], [3, 5, 0], [4, 9, 0]], 3, [0], 'openspec/changes/archive/2026-12-04-share-link'], ['small-fix', '2026-12-02', 'archived', 1, [[3, 4, 7]], 1, [1], 'openspec/changes/archive/2026-12-02-small-fix']],
    specs: [{ p: P('note-share'), ch: [0], reqs: [['링크로 나눈다', '링크로 나눈다', 5, 15, [['E-SHR-1 링크를 만든다', 8], ['E-SHR-2 두 번 눌러도 하나', 12]], [0]], ['링크를 끊는다', '링크를 끊는다', 16, 22, [['끊은 링크', 19]], [0]], ['만료를 고른다', '만료를 고른다', 23, 26, [], [0]]] },
      { p: P('note-list'), ch: [1], reqs: [['목록을 본다', '목록을 본다', 3, 5, [], [1]], ['색으로 찾는다', '색으로 찾는다', 6, 8, [], []]] }, { p: P('misc'), ch: [], reqs: [] }],
    links: [[0, 0, 0, 0, 1, 'tests/share.test.js:3 E-SHR-1'], [0, 0, 0, 1, 0, 'tests/share.test.js:3 E-SHR-1']],
    rules: [[0, 'P1', '어긋남', '링크 주소를 기록에 남김', '급히 고침'], [1, 'P1', '지킴', '목록은 저장소를 읽음', '-']] }
  f.groups = { v: 1, commit: f.core.commit, left: 0, groups: [['G1', '메모 나누기', '메모를 다른 사람에게 보이고 거둔다', 'model', ['book']], ['G2', '메모 보기', '메모를 모아 보고 찾는다', 'person', []]],
    specs: { [P('note-share')]: ['G1', 'model'], [P('note-list')]: ['G2', 'person'], [P('misc')]: ['', ''] }, rules: { [P('note-share')]: [['P2', '남의 메모가 보이지 않아야 함']] },
    code: { [P('note-share')]: { '링크를 끊는다': [[store, 'putNote', 12, '끊은 때를 적음']] } }, tests: { [P('note-share')]: { '링크를 끊는다': [['tests/store.test.js', '메모를 넣는다', 8, '끊은 뒤를 확인']] } }, asked: { [P('note-share')]: ['만료를 고른다'], [P('note-list')]: ['색으로 찾는다'] } }
  return f
}
function other() { const f = specFiles(); f.groups.groups = [['G5', '메모 나누기', '책에 붙인 메모', 'model', ['notes']]]; f.groups.specs = { [P('note-share')]: ['G5', 'model'] }; return f }

export async function specsTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW } = h
  const rows = () => index(NOW).map((r) => r.map((v) => (v === 'memo' ? 'notes' : v === 'till' ? 'book' : v === '아키텍처 memo' ? '아키텍처 notes' : v === '아키텍처 till' ? '아키텍처 book' : v === '스펙 없음' ? '문서 3 · 업무 1' : v)))
  const book = (files = specFiles()) => Object.assign(toSheet(constitutionExample(NOW), { contract: '1.42' }), { 아키텍처: rows(), '아키텍처 notes': pack(files, 300), '아키텍처 book': pack(other()) })
  const open = async (tag, opt, q = '', files) => {
    const x = await newPage('specs-' + tag, opt)
    x.st.book = book(files)
    x.go = (id) => x.page.locator(`#sxBody [data-sx-go="${id}"]`).first()
    x.head = (t) => x.page.locator('#sxBody [data-sx-head]', { hasText: t }).first().waitFor()
    await signIn(x.page, 'https://www.example.com/factory/?space=specs' + q)
    await x.page.locator('#sxBody [data-sx-head], #sxBody .at-empty').first().waitFor(); await hideToast(x.page)
    return x
  }
  const E = 'e:' + P('note-share'), Q = (n, id = 'note-share') => 'q:' + P(id) + '#' + n

  await check('(v1.42) 스펙 — 탭의 차례 · 업무 묶음 → 스펙 → 요구 → 시나리오의 시험 · 구현한 코드(적힌 근거) · 뒤로 · 주소', async () => {
    const { ctx, page, go, head, st } = await open('drill')
    const tabs = await page.locator('#spaces .sp').evaluateAll((n) => n.map((x) => x.dataset.space))
    assert.deepEqual(tabs.filter((t) => ['specs', 'rules', 'atlas'].includes(t)), ['specs', 'rules', 'atlas'])
    assert.deepEqual(await page.locator('.sx-group').evaluateAll((n) => n.map((x) => x.dataset.sxG)), ['G1', 'G2', '-'])
    assert.match(await page.locator('.sx-group.loose').textContent(), /묶지 않음.*스펙 1.*misc.*요구로 나뉘지 않은 문서/)
    // 적힌 근거 1 · AI 추정 1 · 같은 change 만 2 · 못 찾음 1 / 시험은 적힘 1 · 추정 1 · 같은 change 1 · 못 찾음 2
    assert.equal(await page.locator('.sx-top [data-sx-counts]').getAttribute('data-sx-counts'), '1/1/2/1')
    assert.equal(await page.locator('.sx-top [data-sx-tests]').getAttribute('data-sx-tests'), '1/1/1/2')
    await shot(page, 'specs-home-1280.png', true)
    await page.locator('[data-sx-g="G1"]').click(); await head('메모 나누기')
    await go(E).click(); await page.locator('[data-sx-reqs="3"]').waitFor()
    assert.deepEqual(await page.locator('.sx-req .sx-lv').evaluateAll((n) => n.map((x) => x.dataset.sxLv)), ['fact', 'ai', 'change'])
    await page.locator('[data-sx-only="ai"]').click(); await page.locator('[data-sx-reqs="1"]').waitFor()
    await page.locator('[data-sx-only="all"]').click()
    await shot(page, 'specs-spec-1280.png', true)
    await page.locator('[data-sx-tab="b"]').click()
    assert.match(await page.locator('.sx-doc').textContent(), /링크를 만들어야 한다[\s\S]*끊은 링크를 열지/)
    assert.equal(await page.evaluate(() => window.__xss), undefined, '스펙 글의 태그는 실행되지 않는다')
    await page.locator('[data-sx-tab="e"]').click()
    await go(Q('링크로 나눈다')).click(); await head('링크로 나눈다')
    assert.match(await page.locator('[data-sx-scn="0"] [data-sx-code]').textContent(), /E-SHR-1 링크를 만든다3줄/)
    assert.match(await page.locator('[data-sx-scn="1"]').textContent(), /번호가 적힌 시험을 찾지 못했어요/)
    assert.equal(await page.locator(`[data-sx-how="fact"] [data-sx-code="${share}#shareNote"] [data-sx-gh]`).getAttribute('href'), 'https://github.com/example/memo/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9001122334/server/lib/share.js#L5')
    assert.match(await page.locator('[data-sx-how="fact"]').first().textContent(), /이 요구 번호가 적힌 시험이 부름/)
    await shot(page, 'specs-req-1280.png', true)
    const url = page.url()
    await page.locator('[data-sx-back]').click(); await page.locator('[data-sx-reqs="3"]').waitFor()
    await page.goto(url); if (await page.locator('.cb-gate .cb-in').isVisible()) await page.locator('.cb-gate .cb-in').click()
    await head('링크로 나눈다')
    await page.locator('[data-sx-step="1"]').click(); await head('링크를 끊는다')
    await page.locator('#spTab-changes').click()
    assert.ok(!/[?&](sr|sn)=/.test(page.url()))
    assert.equal(st.appends.length, 0)
    await ctx.close()
  })

  await check('(v1.42) 스펙 — 근거의 종류를 가름: AI 추정이 먼저 · 여럿을 함께 바꾼 change 는 약한 근거 · 못 찾은 것을 없다고 하지 않음', async () => {
    const { ctx, page, go, head } = await open('kinds', {}, '&sr=notes&sn=' + encodeURIComponent(Q('링크를 끊는다')))
    await head('링크를 끊는다')
    assert.deepEqual(await page.locator('[data-sx-part="code"] [data-sx-how]').evaluateAll((n) => n.map((x) => x.dataset.sxHow)), ['ai', 'change'])
    assert.match(await page.locator('[data-sx-part="code"] [data-sx-how="ai"]').textContent(), /AI가 고른 코드.*확인해 주세요.*putNote.*끊은 때를 적음/)
    assert.match(await page.locator('[data-sx-part="code"] [data-sx-how="change"]').textContent(), /요구 5개를 함께 바꿨어요.*적혀 있지 않아요[\s\S]*그 change 가 쓴 줄 20/)
    assert.match(await page.locator('[data-sx-part="tests"] [data-sx-how="ai"]').textContent(), /메모를 넣는다/)
    await page.locator('[data-sx-step="1"]').click(); await head('만료를 고른다')
    assert.equal(await page.locator('[data-sx-trace]').getAttribute('data-sx-trace'), 'change')
    // 코드를 찾지 못한 요구 — 목록과 까닭
    await page.locator('.at-crumbs button', { hasText: 'notes 스펙' }).click()
    await page.locator('[data-sx-none="1"]').click(); await head('코드를 찾지 못한 요구 1개')
    await go(Q('색으로 찾는다', 'note-list')).click(); await head('색으로 찾는다')
    assert.match(await page.locator('[data-sx-nocode]').textContent(), /AI가 관련 있어 보이는 코드도 읽었지만.*구현하지 않았다는 뜻은 아니에요/)
    assert.match(await page.locator('[data-sx-notest]').textContent(), /시험이 없다는 뜻은 아니에요/)
    assert.doesNotMatch(await page.locator('#sxBody').textContent(), /시험 없음/)
    await ctx.close()
  })

  await check('(v1.42) 스펙 — 거꾸로: 함수 → 지키는 요구 · 원칙 → 어긋난 기록 · 따르는 스펙 · 추정, 스펙 → 원칙 · 바꾼 change, 돌아오기', async () => {
    const { ctx, page, go, head } = await open('back', {}, '&sr=notes&sn=' + encodeURIComponent(Q('링크를 끊는다')))
    await page.locator('[data-sx-part="code"] [data-sx-how="ai"] .sx-name').click()
    await page.locator('#atBody [data-at-head]', { hasText: 'putNote' }).waitFor()
    const box = page.locator('#atlasView [data-at-col="reqs"]')
    assert.match(await box.textContent(), /이 함수와 이어진 요구 1개링크를 끊는다AI 추정note-share끊은 때를 적음[\s\S]*고친 change만 알아요/)
    await page.locator('[data-at-back]').click(); await head('링크를 끊는다')
    await page.locator('.at-crumbs button', { hasText: 'note-share' }).click(); await page.locator('[data-sx-reqs]').waitFor()
    assert.deepEqual(await page.locator('[data-sx-side="rules"] [data-sx-rule]').evaluateAll((n) => n.map((x) => x.dataset.sxRule + ' ' + x.querySelector('.pill').textContent)), ['P1 어긋난 기록 1', 'P2 AI 추정'])
    assert.match(await page.locator('[data-sx-side="changes"]').textContent(), /share-link.*2026-12-04 · 요구 3/)
    await page.locator('[data-sx-rule="P1"] button').click()
    const rule = page.locator('[data-sx-rulebox="P1"]')
    await rule.locator('[data-sx-fold]').first().waitFor()
    assert.match(await rule.locator('[data-sx-fold="off"][open]').textContent(), /어긋난 change 1개.*share-link.*링크 주소를 기록에 남김.*어긴 까닭: 급히 고침/)
    assert.match(await rule.locator('[data-sx-fold="ok"]').textContent(), /원칙을 지킨 change가 바꾼 스펙 1개[\s\S]*메모 목록/)
    await shot(page, 'specs-rules-1280.png', true)
    await rule.locator('[data-sx-fold="ok"] summary').click()
    await rule.locator('[data-sx-spec="note-list"]').click(); await head('메모 목록')
    await page.locator('[data-sx-back]').click(); await page.locator('#spTab-rules[aria-selected="true"]').waitFor()
    await page.locator('[data-ru-rule="P1"], .ru-rule').first().waitFor()
    await ctx.close()
  })

  await check('(v1.42) 스펙 — 아키텍처 안에 있던 때의 옛 주소는 새 탭의 같은 스펙으로 · 아키텍처에는 지도와 ERD 만', async () => {
    const { ctx, page, head } = await open('old', {}, '')
    await page.goto('https://www.example.com/factory/?space=atlas&ar=notes&ad=specs&an=' + encodeURIComponent(E)); if (await page.locator('.cb-gate .cb-in').isVisible()) await page.locator('.cb-gate .cb-in').click()
    await head('메모 나누기')
    assert.equal(await page.locator('#spTab-specs').getAttribute('aria-selected'), 'true')
    assert.ok(!/[?&]a[rdn]=/.test(page.url()), page.url())
    await page.locator('#spTab-atlas').click(); await page.locator('.at-doc').first().waitFor()
    assert.deepEqual(await page.locator('.at-doc').evaluateAll((n) => n.map((x) => x.dataset.atDoc)), ['map', 'erd'])
    await ctx.close()
  })

  await check('(v1.42) 스펙 — 찾기(묶음 · 스펙 · 요구 · 시나리오 번호 · 함수) · 다른 저장소의 같은 업무 · 글쇠', async () => {
    const { ctx, page, go, head } = await open('find')
    const find = async (t, n) => { await page.fill('#sxQ', t); await page.locator(`[data-sx-found="${n}"]`, { hasText: '「' + t + '」' }).waitFor() }
    await find('E-SHR-2', 1); assert.equal(await go(Q('링크로 나눈다')).count(), 1)
    await find('putNote', 1); assert.equal(await go(Q('링크를 끊는다')).count(), 1)
    await find('없는말', 0)
    await find('메모 나누기', 2)
    await page.locator('[data-sx-go="g:G1"]').focus(); await page.keyboard.press('Enter'); await head('메모 나누기')
    assert.equal(await page.evaluate(() => document.activeElement.hasAttribute('data-sx-head')), true)
    await page.locator('[data-sx-other="book"]').click(); await page.locator('[data-sx-repo="book"][aria-pressed="true"]').waitFor(); await head('메모 나누기')
    assert.match(page.url(), /sr=book&sn=g%3AG5/)
    await ctx.close()
  })

  await check('(v1.42) 스펙 — 묶음 · 이음이 아직 없는 자료도 열림 · 탭이 없는 옛 시트에는 칸이 없음 · 볼 때만 읽음', async () => {
    const files = specFiles(); delete files.trace; delete files.groups
    const { ctx, page, go } = await open('early', {}, '&sr=notes', files)
    assert.match(await page.locator('#sxBody').textContent(), /스펙 3개요구와 이어진 코드 정보가 아직 없어요[\s\S]*아직 업무별로 묶지 않았어요/)
    await page.locator('[data-sx-g="-"]').click(); await go(E).click()
    assert.match(await page.locator('.sx-doc').textContent(), /링크를 만들어야 한다/)
    await ctx.close()
    const late = specFiles(); late.trace.commit = 'f'.repeat(40)
    const l = await open('late', {}, '&sr=notes', late)                       // 이음만 앞선 커밋의 것이면 옛 줄 번호로 새 글을 자르지 않는다
    assert.match(await l.page.locator('[data-sx-late]').textContent(), /앞선 커밋 ffffffff/)
    await l.page.locator('[data-sx-g="G1"]').click(); await l.go(E).click(); await l.go(Q('링크를 끊는다')).click(); await l.head('링크를 끊는다')
    assert.match(await l.page.locator('.sx-doc').textContent(), /그때의 글을 보세요/); assert.equal(await l.page.locator('.sx-doc .md').count(), 0)
    await l.ctx.close()
    const a = await newPage('specs-none')
    await signIn(a.page, 'https://www.example.com/factory/?space=specs'); await boardReady(a.page)
    assert.equal(await a.page.locator('#spTab-specs').count(), 0)
    assert.equal(await a.page.locator('#spTab-changes').getAttribute('aria-selected'), 'true')
    await a.ctx.close()
    const b = await newPage('specs-lazy'), reads = []
    b.st.book = book()
    b.page.on('request', (r) => { if (/batchGet/.test(r.url())) reads.push(decodeURIComponent(r.url())) })
    await signIn(b.page); await boardReady(b.page); await b.page.locator('#spTab-specs').waitFor()
    assert.ok(!reads.some((u) => u.includes('아키텍처 notes')))
    await b.ctx.close()
  })

  await check('(v1.42) 스펙 — 휴대폰 390(밝게 · 어둡게): 넘치지 않음 · 손가락으로 들어가기', async () => {
    for (const colorScheme of ['light', 'dark']) {
      const { ctx, page, go, head } = await open('390-' + colorScheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme }, '&sr=notes')
      await noOverflow(page, 'specs-390-home')
      const [t, b] = await Promise.all([page.locator('#spTab-specs').boundingBox(), page.locator('#spaces .sp-tabs').boundingBox()])
      assert.ok(t.x >= b.x && t.x + t.width <= b.x + b.width, '지금 탭이 보인다')
      await shot(page, `specs-home-390-${colorScheme}.png`, true)
      await page.locator('[data-sx-g="G1"]').tap(); await go(E).tap(); await page.locator('[data-sx-reqs]').waitFor(); await noOverflow(page, 'specs-390-spec')
      await go(Q('링크를 끊는다')).tap(); await head('링크를 끊는다'); await noOverflow(page, 'specs-390-req')
      await shot(page, `specs-req-390-${colorScheme}.png`, true)
      await ctx.close()
    }
  })
}
