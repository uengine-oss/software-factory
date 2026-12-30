// (v1.29 architecture-explorer) 「아키텍처」 칸 — test.mjs 가 끝에서 부른다(같은 가짜 Google). 자료는 지어낸 저장소 둘(memo · till).
//   ONLY='아키텍처 탐색' node dashboard/tools/test.mjs --shots <폴더>
// 보는 것: 현황 탭 → 자료마다 마지막 갱신 · 바탕 커밋 · 뒤처짐 · 실패 까닭, 첫 그림 → 폴더 → 파일 → 함수, 이어진 스펙 · 테이블로 건너가기, 찾기,
// ERD(묶음 · 열 · 이웃), 스펙 본문, 갱신 요청(받은 사건 · 처리 중 · 역할), 자료가 다시 써지는 도중에 읽기, 큰 저장소에서도 상자 수 제한, 글쇠, 탭이 없는 옛 시트, 휴대폰 · 어둡게.
import assert from 'node:assert/strict'
import crypto from 'node:crypto'
import zlib from 'node:zlib'

const HEAD = ['저장소', '자료', '상태', '마지막 갱신', '바탕 커밋', '걸린 초', '요약', '실패 까닭', '실패한 때', '지금 커밋', '앞선 커밋', '확인한 때', 'GitHub', '자료 탭']
const SHA = 'a1b2c3d4e5f60718293a4b5c6d7e8f9001122334', NEW = 'ffeeddccbbaa99887766554433221100ffeeddcc'
const iso = (t) => new Date(t + 9 * 3600e3).toISOString().slice(0, 19) + '+09:00'
export const pack = (files, cell = 45000) => [['이름', '판', '차례', '내용']].concat(Object.keys(files).sort().flatMap((name) => {
  const b = Buffer.from(JSON.stringify(files[name])), ver = crypto.createHash('sha1').update(b).digest('hex').slice(0, 12), t = zlib.gzipSync(b).toString('base64')
  const parts = t.match(new RegExp('.{1,' + cell + '}', 'g'))
  return parts.map((p, i) => [name, ver, `${i + 1}/${parts.length}`, p])
}))

export function memo(commit = SHA) {
  const files = [['server/routes/notes.js', 2, 120, '메모를 읽고 쓰는 주소', 0], ['server/lib/store.js', 2, 200, '메모를 DB 에 저장한다', 0], ['server/lib/share.js', 1, 80, '메모를 다른 사람에게 보인다', 0],
    ['web/views/NoteList.vue', 1, 90, '메모 목록 화면', 0], ['web/views/NoteEdit.vue', 0, 150, '메모 고치기 화면', 0], ['web/lib/api.js', 1, 60, '', 0], ['tests/store.test.js', 1, 40, '', 1]]
  return {
    core: { v: 1, repo: 'memo', gh: 'example/memo', commit, files, uses: [0, 1, 7, 0, 2, 2, 2, 1, 3, 3, 5, 4, 4, 5, 6, 6, 1, 5],
      modules: [['server/lib', 2], ['web/views', 2], ['server/routes', 1], ['web/lib', 1]].map(([path, n]) => ({ path, direct: false, n, minor: false })),
      about: { '': '메모 앱' }, specs: ['openspec/specs/note-share/spec.md'], changes: ['share-link'], links: [[0, 2, 0, 'openspec/specs/note-share/spec.md:L9'], [0, 1, 1, [0]]],
      tableUse: [['public.notes', 1, 12], ['public.shares', 2, 5]], tableSpec: [[0, 'public.shares']] },
    symbols: { commit, syms: [[0, 'listNotes', 'f', 10, ''], [0, 'saveNote', 'f', 30, ''], [1, 'putNote', 'f', 12, '메모 한 줄을 넣는다'], [1, 'getNotes', 'f', 40, ''], [2, 'shareNote', 'f', 5, ''], [3, 'load', 'f', 8, ''], [5, 'post', 'f', 4, '']], calls: [1, 2, 0, 3, 4, 2, 5, 6] },
    notes: { v: 1, commit, left: 0, p: ['server/lib/store.js', 'server/sql/001.sql', 'web/lib/api.js'], r: { '': { d: '메모를 적고 나누는 작은 앱입니다.', e: [[0, 1]] } },
      d: { 'server/lib': { d: '메모를 저장하고 나누는 규칙을 맡는다.', e: [[0, 1]] }, 'web/views': { d: '메모 목록과 고치기 화면을 담는다.', e: [[2, 1]] } }, f: { 'web/lib/api.js': { d: '화면이 서버를 부르는 한 곳이다.', e: [[2, 4]] } },
      s: { 'web/lib/api.js#post': { d: '주소와 글을 받아 서버에 보낸다.', e: [[2, 4]], l: 4 }, 'server/routes/notes.js#listNotes': { d: '줄이 옮겨 간 옛 설명', e: [[0, 1]], l: 99 } },
      t: { '0:public.notes': { c: { color: { d: '목록에서 보이는 메모의 색이다.', k: '종류값', e: [[0, 14]], v: [['yellow', '기본 색', 0, 14], ['pink', '중요한 메모', 0, 15]] }, archived: { k: '상태값', e: [[0, 20]], v: [['y', '보관함으로 옮김', 0, 21]] } } },
        '0:public.shares': { d: '메모를 다른 사람에게 보인 기록이다.', e: [[1, 3]] } } },
    erd: { sqlFiles: 2, testSql: 1, sets: [{ dir: 'server/sql', files: 2, last: 'server/sql/002.sql', views: 0, dynamic: 1, unread: [], unreadCount: 0, elsewhere: [], tables: [
      { id: 'public.notes', schema: 'public', name: 'notes', file: 'server/sql/001.sql', line: 1, desc: '사람이 적은 메모 한 장', from: 'comment', at: ['server/sql/001.sql', 30], cols: ['id', 'title', 'body', 'owner', 'color', 'created_at', 'updated_at', 'archived'].map((n, i) => ({ name: n, type: i ? 'text' : 'uuid', nn: i < 2, ...(n === 'title' ? { desc: '목록에 보이는 제목', from: 'note', at: ['server/sql/001.sql', 3] } : n === 'archived' ? { vals: ['y', 'n'], by: 'check' } : {}) })), pk: ['id'], fks: [], uniq: [] },
      { id: 'public.shares', schema: 'public', name: 'shares', file: 'server/sql/002.sql', line: 3, desc: '', cols: [{ name: 'id', type: 'uuid', nn: true }, { name: 'note_id', type: 'uuid', nn: true }], pk: ['id'], fks: [{ cols: ['note_id'], to: 'public.notes', refs: ['id'], del: 'CASCADE', known: true }], uniq: [] },
      { id: 'public.settings', schema: 'public', name: 'settings', file: 'server/sql/001.sql', line: 20, desc: '', cols: [{ name: 'k', type: 'text', nn: true }], pk: ['k'], fks: [], uniq: [] }] }] },
    specs: { repo: 'memo', specs: [{ k: 'OpenSpec', id: 'note-share', p: 'openspec/specs/note-share/spec.md', t: '메모 나누기', d: '메모를 링크로 나눈다.', r: 1, at: '2026-12-04T10:00:00+09:00', f: 'spec-1' }] },
    'spec-1': { path: 'openspec/specs/note-share/spec.md', body: '# 메모 나누기\n\n## Requirements\n\n### Requirement: 링크로 나눈다\n시스템은 링크를 만들어야 한다(SHALL).\n\n<img src=x onerror="window.__xss=1">' },
  }
}
function till() {   // 큰 저장소 — 폴더 서른 · 파일 900
  const files = [], uses = [], modules = []
  for (let d = 0; d < 30; d++) { modules.push({ path: 'pkg/m' + d, direct: false, n: 30, minor: d >= 14 }); for (let i = 0; i < 30; i++) files.push([`pkg/m${d}/f${i}.js`, 0, 10, '', 0]) }
  for (let i = 0; i < 900; i++) for (const k of [31, 67, 301]) uses.push(i, (i + k) % 900, 1 + (i % 4))
  return { core: { v: 1, repo: 'till', gh: null, commit: SHA, files, uses, modules, about: {}, specs: [], changes: [], links: [], tableUse: [], tableSpec: [] }, symbols: { commit: SHA, syms: [], calls: [] }, erd: { sets: [], sqlFiles: 0, testSql: 0 }, specs: { repo: 'till', specs: [] } }
}
export function index(now) {
  const at = iso(now - 3 * 3600e3), seen = iso(now - 1800e3)
  const r = (repo, doc, st, sum, x = {}) => HEAD.map((h) => ({ 저장소: repo, 자료: doc, 상태: st, '마지막 갱신': at, '바탕 커밋': SHA, '걸린 초': '22.7', 요약: sum, '지금 커밋': SHA, '확인한 때': seen, GitHub: repo === 'memo' ? 'example/memo' : '', '자료 탭': '아키텍처 ' + repo, ...x }[h] ?? ''))
  return [HEAD, r('memo', '구성 요소 지도', '뒤처짐', '파일 7 · 함수 8', { '지금 커밋': NEW, '앞선 커밋': '4' }),
    r('memo', 'ERD', '실패', '테이블 3 · 관계 1', { '실패 까닭': 'SQL 문법기가 멈춤', '실패한 때': iso(now - 3600e3), '지금 커밋': NEW }), r('memo', '스펙 문서', '최신', '문서 1'),
    ...[['구성 요소 지도', '파일 900 · 함수 0'], ['ERD', 'SQL 없음'], ['스펙 문서', '스펙 없음']].map(([d, s]) => r('till', d, '최신', s, { '확인한 때': iso(now - 5 * 3600e3) }))]
}

export async function atlasTests(h) {
  const { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, freshBook, NOW } = h
  const book = () => Object.assign(freshBook(), { 아키텍처: index(NOW), '아키텍처 memo': pack(memo(), 300), '아키텍처 till': pack(till()) })
  const open = async (tag, opt, stand, q = '') => {
    const x = await newPage('atlas-' + tag, opt, stand)
    x.st.book = book()
    x.at = (id) => x.page.locator(`#atBody [data-at-go="${id}"]`).first()
    x.head = (t) => x.page.locator('#atBody [data-at-head]', { hasText: t }).first().waitFor()
    if (q !== null) { await signIn(x.page, 'https://www.example.com/factory/?space=atlas' + q); await x.page.locator('#atBody [data-at-head], #atBody .at-empty').first().waitFor(); await hideToast(x.page) }
    return x
  }

  await check('(v1.29) 아키텍처 탐색 — 첫 그림 → 폴더 → 파일 → 함수 · 이어진 스펙 · 테이블 · 뒤로 · 주소로 다시 열기', async () => {
    const { ctx, page, at, head, st } = await open('drill')
    assert.equal(await page.locator('#spTab-atlas').getAttribute('aria-selected'), 'true')
    assert.equal(await page.locator('.at-pic .at-node').count(), 4)
    assert.deepEqual((await page.locator('.at-frame span').allTextContents()).sort(), ['server/', 'web/'])
    assert.match(await page.locator('[data-at-about]').textContent(), /작은 앱입니다.*AI 가 씀.*근거 store\.js:1.*메모 앱.*명시 · README/)
    // 시험 파일의 연결은 그림에 없다: routes→lib · views→lib 둘뿐
    assert.equal(await page.locator('.at-pic .at-edge:not(.off)').count(), 2)
    await shot(page, 'atlas-map-1280.png', true)
    await at('d:server/lib').click()
    await head('server/lib')
    assert.match(await page.locator('[data-at-col="in"]').textContent(), /server\/routes\s*9번/)
    await at('f:server/lib/store.js').click()
    await head('store.js')
    assert.equal(await page.locator('[data-at-gh]').getAttribute('href'), `https://github.com/example/memo/blob/${SHA}/server/lib/store.js`)
    assert.match(await page.locator('[data-at-col="specs"]').textContent(), /같은 change 가 고침 · share-link/)
    await at('s:putNote').click()
    await head('putNote')
    assert.deepEqual((await page.locator('[data-at-col="in"] .at-i-n').allTextContents()).sort(), ['saveNote', 'shareNote'])
    const url = page.url()
    await page.locator('[data-at-back]').click(); await head('store.js')
    await at('t:public.notes').click(); await head('notes')
    assert.equal(await page.locator('[data-at-doc="erd"]').getAttribute('aria-pressed'), 'true')
    await at('t:public.shares').click(); await head('shares')
    await at('e:openspec/specs/note-share/spec.md').click(); await page.locator('#sxBody [data-sx-head]', { hasText: '메모 나누기' }).waitFor()   // (v1.42) 스펙 문서는 「스펙」 칸에서
    assert.match(await page.locator('.sx-doc').textContent(), /링크를 만들어야 한다/)
    assert.equal(await page.evaluate(() => window.__xss), undefined, '스펙 글의 태그는 실행되지 않는다')
    assert.match(await page.locator('[data-sx-side="files"]').textContent(), /share\.js/)
    // 주소를 다시 열면 같은 자리
    assert.match(decodeURIComponent(url), /an=s:server\/lib\/store\.js#putNote#12/)
    await page.goto(url); if (await page.locator('.cb-gate .cb-in').isVisible()) await page.locator('.cb-gate .cb-in').click(); await head('putNote')
    // 다른 칸으로 가면 주소에서 빠진다
    await page.locator('#spTab-changes').click()
    assert.ok(!/[?&](ar|an|ad)=/.test(page.url()))
    assert.equal(st.appends.length, 0)
    await ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 자료마다 마지막 갱신 · 바탕 커밋 · 뒤처짐 · 실패 까닭 · 오래 확인하지 않음', async () => {
    const { ctx, page } = await open('status')
    const s = page.locator('.at-status')
    assert.match(await s.textContent(), /마지막 갱신 3시간 전/)
    assert.match(await s.textContent(), /바탕 커밋 a1b2c3d4 · 만드는 데 23초/)
    assert.equal(await s.locator('[data-at-pill]').textContent(), '뒤처짐 · 새 커밋 4개')
    await page.locator('[data-at-doc="erd"]').click()
    await page.locator('.at-node.tbl').first().waitFor()                // 실패해도 지난번 자료는 보인다
    assert.match(await page.locator('[data-at-err]').textContent(), /SQL 문법기가 멈춤 · 아래는 지난번에 만든 것/)
    assert.match(await page.locator('[data-at-doc="erd"]').textContent(), /갱신 3시간 전실패/)
    await page.locator('[data-at-repo="till"]').click()
    assert.match(await page.locator('[data-at-quiet]').textContent(), /5시간 전부터 저장소를 확인하지 않았어요/)
    await ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — ERD: 외래 키 묶음 · 상자의 열 · 이웃 · 이어지지 않은 테이블', async () => {
    const { ctx, page, at, head } = await open('erd', {}, {}, '&ar=memo&ad=erd')
    assert.deepEqual(await page.locator('.at-node.tbl .at-t-h').allTextContents(), ['shares', 'notes'])
    assert.match(await at('t:public.notes').textContent(), /PKid.*\+ 열 2개/s)
    const e = page.locator('.at-pic.erd .at-edge')
    assert.equal(await e.count(), 1)
    assert.match(await e.getAttribute('marker-start'), /atMany/)
    await shot(page, 'atlas-erd-1280.png', true)
    await page.locator('[data-at-group="-"]').click()
    await at('t:public.settings').waitFor()
    await page.locator('[data-at-group="public.notes"]').click()
    await at('t:public.notes').click(); await head('notes')
    assert.equal(await page.locator('[data-at-cols] > li').count(), 8)
    assert.match(await page.locator('[data-at-col="in"]').textContent(), /shares[\s\S]*note_id · 지우면 함께 지움/)
    await ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 설명: 어디서 온 말인지 · 근거 · 정해진 값의 뜻, 글쇠와 휴대폰으로 열기, 설명이 아직 없는 자료', async () => {
    const { ctx, page, at, head } = await open('says', {}, {}, '&ar=memo&ad=erd')
    assert.match(await at('t:public.notes').textContent(), /사람이 적은 메모 한 장/)
    assert.equal(await page.locator('[data-at-none]').getAttribute('data-at-none'), '1/9')
    assert.match(await at('t:public.shares').textContent(), /AI메모를 다른 사람에게 보인 기록이다/)
    await at('t:public.notes').click(); await head('notes')
    const top = page.locator('.at-now .at-say').first(), cell = (n) => page.locator(`[data-at-c="${n}"]`)
    assert.match(await top.textContent(), /사람이 적은 메모 한 장명시 · SQL 설명 근거 001\.sql:30/)
    // 닫힌 줄에서 이미 보이는 것: 담는 값 · 종류 · 값 목록
    assert.match(await cell('title').locator('summary').textContent(), /목록에 보이는 제목/)
    assert.match(await cell('color').locator('summary').textContent(), /종류값AI목록에서 보이는 메모의 색이다\.yellowpink/)
    assert.deepEqual(await cell('archived').locator('summary code').allTextContents(), ['y', 'n'])
    // 글쇠로 열기
    await cell('color').locator('summary').focus(); await page.keyboard.press('Enter')
    await page.locator('[data-at-c="color"][open]').waitFor()
    assert.match(await cell('color').locator('.at-c-more').textContent(), /AI 가 씀[\s\S]*코드에서 본 값 · AI 가 읽음[\s\S]*yellow[\s\S]*기본 색[\s\S]*중요한 메모/)
    assert.equal(await cell('color').locator('[data-at-ev="server/lib/store.js:15"]').getAttribute('href'), `https://github.com/example/memo/blob/${SHA}/server/lib/store.js#L15`)
    await cell('archived').locator('summary').click()
    assert.match(await cell('archived').locator('.at-c-more').textContent(), /정해진 값 · 명시 CHECK 제약[\s\S]*보관함으로 옮김[\s\S]*설명 없음/)
    await page.locator('[data-at-all]').click()
    assert.equal(await page.locator('.at-cols details[open]').count(), 8)
    assert.match(await cell('body').locator('.at-c-more').textContent(), /설명 없음 — 적힌 글이 없고/)
    await shot(page, 'atlas-table-1280.png', true)
    // 파일 · 함수 — 옮겨 간 줄의 옛 설명은 보이지 않는다
    await page.fill('#atQ', 'color'); await page.locator('[data-at-found]').waitFor(); await at('t:public.notes').waitFor()
    await page.fill('#atQ', 'api.js'); await at('f:web/lib/api.js').click(); await head('api.js')
    assert.match(await page.locator('.at-now .at-say').first().textContent(), /화면이 서버를 부르는 한 곳이다\.AI 가 씀 근거 api\.js:4/)
    assert.match(await at('s:post').textContent(), /AI주소와 글을 받아/)
    await page.fill('#atQ', 'listNotes'); await at('s:listNotes').click(); await head('listNotes')
    assert.equal(await page.locator('.at-now [data-at-from]').getAttribute('data-at-from'), 'none')
    await ctx.close()
    const y = await open('says-m', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: 'dark' }, {}, '&ar=memo&ad=erd&an=' + encodeURIComponent('t:public.notes'))
    await y.page.locator('[data-at-c="color"] summary').tap()
    await y.page.locator('[data-at-c="color"][open] [data-at-vals="2"]').waitFor()
    await noOverflow(y.page)
    await shot(y.page, 'atlas-table-390.png', true)
    await y.ctx.close()
    const z = await open('says-none', {}, {}, null)   // 설명을 쓰기 전의 자료
    const old = memo(); delete old.notes; z.st.book['아키텍처 memo'] = pack(old, 300)
    await signIn(z.page, 'https://www.example.com/factory/?space=atlas&ar=memo&ad=erd&an=' + encodeURIComponent('t:public.shares')); await z.head('shares')
    assert.match(await z.page.locator('.at-now [data-at-from="none"]').first().textContent(), /설명 없음/)
    await z.ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 갱신 요청: 받은 사건 한 줄 · 처리 중 · 역할 없는 사람은 못 누름', async () => {
    const { ctx, page, st } = await open('refresh')
    const b = page.locator('[data-at-refresh]')
    await b.click()
    await page.locator('[data-at-pill="요청됨"]').waitFor()
    await page.waitForFunction(() => document.querySelector('[data-at-refresh]').disabled)
    for (let i = 0; i < 100 && !st.appends.length; i++) await new Promise((ok) => setTimeout(ok, 50))
    const row = st.appends[0].body.values[0]
    assert.deepEqual(row.slice(2), ['memo', 'atlas-refresh', ''])
    await page.locator('.at-status [role="status"]', { hasText: '갱신 요청을 보냈어요' }).waitFor()
    assert.equal(st.appends.length, 1)
    await ctx.close()
    const x = await newPage('atlas-role')
    x.st.book = Object.assign(book(), { 역할: [['이메일', '이름', 'PO'], ['po@example.com', '하윤', true]] })
    await signIn(x.page, 'https://www.example.com/factory/?space=atlas')
    await x.page.locator('[data-at-why]').waitFor()
    assert.equal(await x.page.locator('[data-at-refresh]').isDisabled(), true)
    await x.ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 찾기: 파일 · 함수 · 테이블 · 스펙, 없으면 안내', async () => {
    const { ctx, page, at, head } = await open('find')
    await page.fill('#atQ', 'share')
    await page.locator('[data-at-found]').waitFor()
    for (const id of ['f:server/lib/share.js', 's:shareNote', 't:public.shares', 'e:openspec/specs/note-share/spec.md']) assert.equal(await at(id).count(), 1, id)
    await at('s:shareNote').click(); await head('shareNote')
    assert.equal(await page.inputValue('#atQ'), '')
    await page.fill('#atQ', '없는이름')
    await page.locator('[data-at-found="0"]').waitFor()
    await ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 큰 저장소도 상자 열넷까지, 상자마다 선 둘까지 · 글쇠로 들어가기', async () => {
    const { ctx, page, head } = await open('big', {}, {}, '&ar=till')
    assert.equal(await page.locator('.at-pic .at-node').count(), 14)
    const n = await page.locator('.at-pic .at-edge:not(.off)').count()
    assert.ok(n > 0 && n <= 28, String(n))
    // 상자끼리 겹치지 않는다
    const over = await page.locator('.at-node').evaluateAll((ns) => { const r = ns.map((x) => x.getBoundingClientRect()); return r.some((a, i) => r.some((b, j) => i < j && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)) })
    assert.equal(over, false)
    await page.locator('.at-node').first().focus()
    assert.ok(await page.locator('.at-pic.lit .at-edge.out, .at-pic.lit .at-edge.in').count() > 0)
    const go = await page.locator('.at-node').first().getAttribute('data-at-go')
    await page.keyboard.press('Enter')
    await head(go.slice(2))
    assert.equal(await page.evaluate(() => document.activeElement.hasAttribute('data-at-head')), true)
    assert.ok(await page.locator('[data-at-col="files"] .at-item').count() <= 8)
    await ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 다시 써지는 도중의 자료는 섞지 않고 다시 읽음 · 끝내 안 되면 안내', async () => {
    const x = await newPage('atlas-mix')
    x.st.book = book()
    const good = x.st.book['아키텍처 memo'], other = pack(memo(NEW), 300)
    const i = good.findIndex((r) => r[0] === 'core')
    x.st.book['아키텍처 memo'] = good.map((r, k) => (k === i + 1 ? other.find((o) => o[0] === 'core' && o[2] === r[2]) : r))   // 두 번째 조각만 새 판
    setTimeout(() => { x.st.book['아키텍처 memo'] = good }, 2500)
    await signIn(x.page, 'https://www.example.com/factory/?space=atlas')
    await x.page.locator('.at-pic .at-node').first().waitFor()
    await x.ctx.close()
    const y = await newPage('atlas-gone')
    y.st.book = Object.assign(book(), { '아키텍처 memo': [['이름', '판', '차례', '내용']] })
    await signIn(y.page, 'https://www.example.com/factory/?space=atlas')
    await y.page.locator('#atBody .at-empty.bad').waitFor({ timeout: 20000 })
    assert.match(await y.page.locator('#atBody').textContent(), /아직 시트에 없어요[\s\S]*다시 읽기/)
    await y.ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 탭이 없는 옛 시트에는 칸이 없고, 자료는 볼 때만 읽음', async () => {
    const a = await newPage('atlas-old')
    await signIn(a.page, 'https://www.example.com/factory/?space=atlas'); await boardReady(a.page)
    assert.equal(await a.page.locator('#spTab-atlas').count(), 0)
    await a.ctx.close()
    const b = await newPage('atlas-lazy')
    b.st.book = book()
    const reads = []
    b.page.on('request', (r) => { if (/batchGet/.test(r.url())) reads.push(decodeURIComponent(r.url())) })
    await signIn(b.page); await boardReady(b.page)
    await b.page.locator('#spTab-atlas').waitFor()
    assert.ok(!reads.some((u) => u.includes('아키텍처 memo')))
    await b.ctx.close()
  })

  await check('(v1.29) 아키텍처 탐색 — 휴대폰 390(어둡게): 넘치지 않음 · 두 줄 상자 · 들어가기', async () => {
    const { ctx, page, at, head } = await open('390', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' })
    await noOverflow(page, 'atlas-390-map')
    await shot(page, 'atlas-map-390-dark.png', true)
    await at('d:server/lib').tap(); await head('server/lib')
    // 좁은 화면에서는 지금 것이 맨 위
    const [now, left] = await Promise.all([page.locator('[data-at-now]').boundingBox(), page.locator('[data-at-col="in"]').boundingBox()])
    assert.ok(now.y < left.y)
    await noOverflow(page, 'atlas-390-dir')
    await page.locator('[data-at-doc="erd"]').tap(); await page.locator('.at-node.tbl').first().waitFor()
    await noOverflow(page, 'atlas-390-erd')
    await shot(page, 'atlas-erd-390-dark.png', true)
    await ctx.close()
  })
}
