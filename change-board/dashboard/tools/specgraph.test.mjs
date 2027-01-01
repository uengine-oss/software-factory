// (v1.45 spec-relation-mindmap) 스펙의 「관계 그림」 — test.mjs 가 끝에서 부른다(같은 가짜 Google). 저장소 · 스펙 · 코드 · 테이블 모두 지어낸 예시(모임 예약 앱).
//   ONLY='v1.45' node dashboard/tools/test.mjs --shots <폴더>
// 보는 것: 그림을 열 때만 받기, 누른 것의 이웃만 읽기, 펼쳐도 놓인 자리가 그대로, 접기 · 가운데로 · 되돌리기 · 감추기 · 주소, 근거를 모양과 글로 가름,
// 찾지 못한 시험, 바뀐 범위와 돌릴 시험, 이웃이 아주 많은 스펙, 이음이 없는 스펙, 자료를 못 읽는 때, 글쇠, 휴대폰.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { constitutionExample } from './example.mjs'
import { index, pack, memo } from './atlas.test.mjs'

const P = (id) => 'openspec/specs/' + id + '/spec.md'
const SPECS = [['room-booking', '방 예약', '방과 시간을 골라 예약한다.'], ['room-list', '방 목록', '쓸 수 있는 방을 보인다.'], ['booking-notice', '예약 알림', '예약이 바뀌면 알린다.'], ['calendar-sync', '달력 맞추기', '예약을 달력에 올린다.'],
  ['member-roles', '구성원 역할', '누가 무엇을 할 수 있는지 정한다.'], ['usage-report', '이용 보고서', '방을 얼마나 썼는지 보인다.'], ['big-catalog', '설비 목록', '설비를 모아 보인다.'], ['lonely-note', '운영 메모', '운영하며 적어 둔 글.']]
const C = { book: 'server/lib/booking.js', room: 'server/lib/rooms.js', notice: 'server/lib/notice.js', cal: 'server/lib/calendar.js', role: 'server/lib/roles.js', view: 'web/views/Booking.vue', t1: 'tests/booking.test.js', t2: 'tests/notice.test.js', t3: 'tests/rooms.test.js' }

export function mapFiles() {
  const f = memo(), commit = f.core.commit, body = (t) => '# ' + t + '\n\n적어 둔 글.'
  f.specs = { repo: 'notes', specs: SPECS.map(([id, t, d], i) => ({ k: 'OpenSpec', id, p: P(id), t, d, r: 1, at: '2026-12-0' + (1 + (i % 4)) + 'T10:00:00+09:00', f: 'spec-' + id })) }
  delete f['spec-1']
  SPECS.forEach(([id, t]) => { f['spec-' + id] = { path: P(id), body: body(t) } })
  const files = [[C.book, 4, 210, '', 0], [C.room, 2, 120, '', 0], [C.notice, 2, 90, '', 0], [C.cal, 1, 80, '', 0], [C.role, 1, 40, '', 0], [C.view, 1, 150, '', 0], [C.t1, 0, 80, '', 1], [C.t2, 0, 50, '', 1], [C.t3, 0, 50, '', 1]]
  for (let i = 0; i < 60; i++) files.push(['server/items/item' + i + '.js', 1, 20, '', 0])
  const T = ['public.bookings', 'public.rooms', 'public.notices', 'public.members']
  f.core = { ...f.core, repo: 'notes', files, uses: [5, 0, 3, 0, 1, 2, 0, 2, 4, 0, 4, 1, 3, 0, 1, 6, 0, 5, 7, 2, 3, 8, 1, 2], specs: SPECS.map((s) => P(s[0])), changes: ['open-booking'], links: [], tableUse: [[T[0], 0, 12], [T[1], 1, 8], [T[2], 2, 5], [T[0], 3, 20], [T[3], 4, 6]], tableSpec: [[0, T[0]]], modules: [{ path: 'server/lib', direct: false, n: 5, minor: false }], about: {} }
  f.symbols = { commit, syms: [[0, 'makeBooking', 'f', 10, ''], [0, 'cancelBooking', 'f', 60, ''], [0, 'overlaps', 'f', 120, ''], [1, 'openRooms', 'f', 8, ''], [2, 'sendNotice', 'f', 4, ''], [3, 'pushEvent', 'f', 18, ''], [4, 'canBook', 'f', 5, '']], calls: [0, 2, 0, 4, 0, 6, 1, 4, 5, 0] }
  const tb = (id, fks) => ({ id, schema: 'public', name: id.slice(7), file: 'server/sql/001.sql', line: 1, desc: '', cols: [{ name: 'id', type: 'uuid', nn: true }], pk: ['id'], fks: (fks || []).map(([to, c]) => ({ cols: [c], to, refs: ['id'], del: '', known: true })), uniq: [] })
  f.erd = { sqlFiles: 1, testSql: 0, sets: [{ dir: 'server/sql', files: 1, last: 'server/sql/001.sql', views: 0, dynamic: 0, unread: [], unreadCount: 0, elsewhere: [], tables: [tb(T[0], [[T[1], 'room_id'], [T[3], 'member_id']]), tb(T[1]), tb(T[2], [[T[0], 'booking_id']]), tb(T[3])] }] }
  const code = [[C.book, 'makeBooking', 10, 'f', 0], [C.book, 'cancelBooking', 60, 'f', 0], [C.book, 'overlaps', 120, 'f', 0], [C.room, 'openRooms', 8, 'f', 0], [C.notice, 'sendNotice', 4, 'f', 0], [C.cal, 'pushEvent', 18, 'f', 0],
    [C.t1, 'E-BK-1 빈 시간에 예약한다', 5, 't', 1], [C.t1, 'E-BK-2 겹치면 막는다', 22, 't', 1], [C.t2, '예약이 바뀌면 알린다', 6, 't', 1]]
  const N0 = code.length
  for (let i = 0; i < 60; i++) code.push(['server/items/item' + i + '.js', 'item' + i, 3, 'f', 0])
  const req = (name, line, scns = [], ch = []) => [name, name, line, line + 6, scns, ch]
  const big = Array.from({ length: 60 }, (_, i) => req('설비 ' + (i + 1) + '을 보인다', 5 + i * 8))
  const reqs = { 'room-booking': [req('빈 시간에 예약한다', 5, [['E-BK-1 빈 시간에 예약한다', 7]], [0]), req('겹치는 예약을 막는다', 14, [['E-BK-2 겹치면 막는다', 16]], [0]), req('예약을 취소한다', 22, [], [0]), req('되풀이 예약을 만든다', 30), req('예약한 사람만 고친다', 38), req('지난 예약은 고치지 않는다', 46)],
    'room-list': [req('빈 방만 보인다', 5)], 'booking-notice': [req('바뀌면 알린다', 5)], 'calendar-sync': [req('달력에 올린다', 5)], 'member-roles': [req('역할을 정한다', 5)], 'usage-report': [req('달마다 센다', 5)], 'big-catalog': big, 'lonely-note': [] }
  f.trace = { v: 1, repo: 'notes', commit, code, changes: [['open-booking', '2026-12-04', 'archived', 3, [[0, 30, 0], [1, 12, 0], [4, 5, 0]], 3, [0, 1], 'openspec/changes/archive/2026-12-04-open-booking']], specs: SPECS.map(([id], i) => ({ p: P(id), ch: i < 2 ? [0] : [], reqs: reqs[id] })),
    links: [[0, 0, 0, 0, 1, C.t1 + ':5 E-BK-1'], [0, 0, 0, 6, 0, C.t1 + ':5 E-BK-1'], [0, 1, 0, 2, 1, C.t1 + ':22 E-BK-2'], [0, 1, 0, 7, 0, C.t1 + ':22 E-BK-2'], [2, 0, -1, 4, 2, ''], [3, 0, -1, 0, 2, '']].concat(big.map((_, i) => [6, i, -1, N0 + i, 2, ''])), rules: [] }
  f.groups = { v: 1, commit, left: 0, groups: [['G1', '방 예약', '방을 찾고 예약한다', 'model', []]], specs: Object.fromEntries(SPECS.map((s) => [P(s[0]), ['G1', 'model']])), rules: {},
    code: { [P('room-booking')]: { '예약한 사람만 고친다': [[C.role, 'canBook', 5, '예약한 사람인지 확인함']] }, [P('room-list')]: { '빈 방만 보인다': [[C.room, 'openRooms', 8, '빈 방을 거름']] } }, tests: { [P('room-booking')]: { '예약을 취소한다': [[C.t2, '예약이 바뀌면 알린다', 6, '취소한 뒤를 확인']] } }, asked: {} }
  f.rel = { v: 1, repo: 'notes', commit, specs: SPECS.map((s) => P(s[0])),
    pairs: [[0, 1, 2.1, [['t', 1, [T[1]]], ['g', 1, ['open-booking']]]], [0, 2, 4, [['n', 1, 12], ['c', 1, ['sendNotice']]]], [0, 3, 2.5, [['c', 1, ['makeBooking']], ['t', 1, [T[0]]]]], [0, 4, 3, [['n', 0, 41]]], [0, 5, 0.4, [['g', 1, ['open-booking']]]], [2, 3, 1, [['t', 1, [T[0]]]]]],
    tables: [[0, T[0], 0, P('room-booking'), 9], [0, T[1], 1, C.room, 8], [2, T[2], 0, P('booking-notice'), 6], [3, T[0], 1, C.cal, 20], [1, T[1], 0, 'openspec/specs/room-list/e2e/README.md', 4]], uses: [[C.book, 'makeBooking', T[0], 12], [C.notice, 'sendNotice', T[2], 5]] }
  f.scopes = { 'open-booking': { ok: true, changed: [C.book, C.notice], selected: 2, all: 9, tests: [{ test: C.t1, module: '', why: '의존', path: [C.t1, C.book], also: [] }, { test: C.t2, module: '', why: '의존', path: [C.t2, C.notice], also: ['계약 — 정해 둔 계약 시험'] }], widened: [{ file: 'package.json', why: '빌드 설정', modules: [''], tests: 9 }], unmatched: [{ file: 'docs/use.md', why: '문서' }] } }
  return f
}
const rows = (now) => index(now).map((r) => r.map((v) => (v === 'memo' ? 'notes' : v === '아키텍처 memo' ? '아키텍처 notes' : v === '스펙 없음' ? '문서 8 · 업무 1' : v)))

export async function specGraphTests(h) {
  const { check, newPage, signIn, shot, noOverflow, hideToast, toSheet, NOW } = h
  const open = async (tag, opt, id = 'room-booking', files = mapFiles(), q = '', before) => {
    const x = await newPage('sg-' + tag, opt)
    x.st.book = Object.assign(toSheet(constitutionExample(NOW), { contract: '1.42' }), { 아키텍처: rows(NOW), '아키텍처 notes': pack(files, 300) })
    x.reads = []; x.gets = []; if (before) before(x)
    const tab = x.st.book['아키텍처 notes']
    x.docs = () => [...new Set(x.reads.flatMap((u) => [...u.matchAll(/'아키텍처 notes'!A(\d+):D(\d+)/g)].map((m) => tab[+m[1] - 1][0])))].sort()   // 내용까지 읽은 자료 이름
    x.page.on('request', (r) => { const u = decodeURIComponent(r.url()); x.gets.push(u); if (/batchGet/.test(u)) x.reads.push(u) })
    x.n = (k) => x.page.locator(`[data-sg-n=${JSON.stringify(k)}]`)
    x.where = () => x.page.evaluate(() => Object.fromEntries([...document.querySelectorAll('[data-sg-n]')].map((n) => { const r = n.getBoundingClientRect(); return [n.dataset.sgN, [Math.round(r.x), Math.round(r.y)]] })))
    /* 가운데를 0,0 으로 본 자리 — 그림이 왼쪽 · 위로 자라도 같은 값이어야 한다 */
    x.at = () => x.page.evaluate(() => { const n = [...document.querySelectorAll('[data-sg-n]')], f = (v) => Math.round(parseFloat(v)), r = n.find((y) => y.classList.contains('root')); return Object.fromEntries(n.map((y) => [y.dataset.sgN, [f(y.style.left) - f(r.style.left), f(y.style.top) - f(r.style.top), f(y.style.width), f(y.style.height)]])) })
    x.ms = () => x.page.locator('[data-sg-view]').getAttribute('data-sg-ms').then(Number)
    x.side = () => x.page.locator('[data-sg-side]').innerText()
    x.so = () => new URL(x.page.url()).searchParams.get('so') || ''
    x.settle = async () => { await x.page.waitForFunction(() => { const v = document.querySelector('[data-sg-view]'); if (!v || v.dataset.sgRun || !v.dataset.sgMs) return false; const k = v.scrollLeft + ',' + v.scrollTop + ',' + v.dataset.sgCount, same = window.__sgk === k; window.__sgk = k; return same }, null, { polling: 120 }) }
    await signIn(x.page, 'https://www.example.com/factory/?space=specs&sr=notes&sn=' + encodeURIComponent((q === null ? 'e:' : 'm:') + P(id)) + (q ? '&so=' + encodeURIComponent(q) : ''))
    await x.page.locator(q === null ? '#sxBody [data-sx-head]' : '[data-sg-n], [data-sx-graph-retry]').first().waitFor(); await hideToast(x.page)
    if (q !== null) await x.settle()
    return x
  }
  const E = (id) => 'e:' + P(id)
  const same = (a, b, why) => Object.keys(a).filter((k) => b[k]).forEach((k) => assert.deepEqual(b[k], a[k], why + ' — ' + k))
  const apart = (at) => { const l = Object.entries(at); l.forEach(([a, p], i) => l.slice(i + 1).forEach(([b, q]) => assert.ok(p[0] + p[2] <= q[0] || q[0] + q[2] <= p[0] || p[1] + p[3] <= q[1] || q[1] + q[3] <= p[1], '겹침 ' + a + ' × ' + b))) }
  const ROOT = E('room-booking'), Q = (n) => 'q:' + P('room-booking') + '#' + n, took = {}

  await check('(v1.45) 관계 그림 — 열 때만 파일을 받고, 누른 것의 이웃만 읽는다', async () => {
    const a = await open('lazy', {}, 'room-booking', mapFiles(), null)
    assert.ok(!a.gets.some((u) => /specgraph/.test(u)), '글을 볼 때는 그림 파일을 받지 않는다')
    assert.ok(!a.docs().includes('rel') && !a.docs().includes('symbols'))
    assert.deepEqual(await a.page.locator('[data-sx-tab]').allInnerTexts().then((l) => l.map((t) => t.replace(/\s+/g, ' ').trim())), ['요구 6', '원문', '관계 그림'])
    const had = a.docs()
    await a.page.locator('[data-sx-tab="m"]').click(); await a.n(ROOT).waitFor(); await a.settle()
    assert.equal(a.gets.filter((u) => /specgraph\.js/.test(u)).length, 1); assert.equal(a.gets.filter((u) => /specgraph\.css/.test(u)).length, 1)
    assert.deepEqual(a.docs().filter((d) => !had.includes(d)), ['rel'], '처음에는 스펙끼리의 이음만 더 읽는다')
    took['처음 그림'] = await a.ms()
    const g = a.n(ROOT + '|c'); if (await g.getAttribute('aria-expanded') !== 'true') { await g.click(); await a.settle() }
    const fn = a.n('c:' + C.book + '#makeBooking'); await fn.click(); await a.settle()
    assert.ok(a.docs().includes('symbols')); assert.ok(!a.docs().includes('erd'), '테이블을 누르기 전에는 테이블 관계를 읽지 않는다')
    took['함수(자료를 처음 읽음)'] = await a.ms()
    const n = a.reads.length
    await fn.locator('.sg-fold').click(); await a.settle(); await fn.click(); await a.settle()
    assert.equal(a.reads.length, n, '접었다 다시 펼칠 때는 다시 읽지 않는다'); took['함수(다시)'] = await a.ms()
    assert.equal(a.gets.filter((u) => /specgraph\.js/.test(u)).length, 1)
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 펼쳐도 놓인 자리가 그대로, 접기 · 되돌리기 · 가운데로 · 주소', async () => {
    const a = await open('place'), first = await a.at(); apart(first)
    const one = E('calendar-sync')
    await a.n(one).click(); await a.settle()
    const two = await a.at(); same(first, two, '펼친 뒤'); apart(two); assert.ok(Object.keys(two).length > Object.keys(first).length)
    const q = Q('빈 시간에 예약한다'); if (!two[q]) { await a.n(ROOT + '|q').click(); await a.settle() }
    await a.n(q).click(); await a.settle()
    const three = await a.at(); same(two, three, '한 번 더 펼친 뒤'); apart(three)
    const so = a.so(); assert.ok(so && !so.includes('openspec/specs/'), '주소에는 짧은 이름으로')
    await a.n(one).locator('.sg-fold').click(); await a.settle()
    const folded = await a.at(); same(three, folded, '접은 뒤'); assert.ok(!folded[one + '|q'] && !folded[one + '|t'])
    await a.page.locator('[data-sg-do="undo"]').click()
    assert.deepEqual(await a.at(), three, '되돌리면 자리까지 그대로')
    const b = await open('place-link', {}, 'room-booking', mapFiles(), so)
    assert.deepEqual(await b.at(), three, '주소로 열면 같은 그림'); await b.ctx.close()
    // 되돌린 뒤에는 접으려고 고른 것이 그대로 골라져 있다(한 번 더 누르면 접힌다) — 상세의 단추를 바로 누른다
    assert.match(await a.side(), /달력 맞추기|calendar-sync/); await a.page.locator('[data-sg-side] [data-sg-do="center"]').click(); await a.settle()
    assert.equal(await a.page.locator('.sg-n.root').getAttribute('data-sg-n'), one); apart(await a.at())
    assert.match(a.so(), /^e:@calendar-sync~/)
    await a.page.locator('[data-sg-do="undo"]').click(); assert.deepEqual(await a.at(), three)
    await a.page.locator('[data-sg-do="first"]').click(); await a.settle(); assert.deepEqual(await a.at(), first)
    await a.n(one).click(); await a.settle(); await a.page.locator('[data-sg-side] [data-sg-do="text"]').click(); await a.page.locator('[data-sx-tab="e"][aria-pressed="true"]').waitFor()
    assert.equal(new URL(a.page.url()).searchParams.get('sn'), one); assert.equal(a.so(), '')
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 근거를 선의 모양과 글로 가르고, 종류와 근거를 감춘다', async () => {
    const a = await open('why')
    const dash = (id) => a.page.locator(`[data-sg-l=${JSON.stringify(id)}]`).evaluate((n) => getComputedStyle(n).strokeDasharray)
    const f = await dash(E('booking-notice')), g = await dash(E('usage-report'))
    assert.equal(f, 'none'); assert.notEqual(g, 'none')
    await a.n(E('booking-notice')).focus(); await a.n(E('booking-notice')).click(); await a.settle()
    const why = await a.page.locator('[data-sg-why]').first().innerText()
    assert.match(why, /왜 이어졌나요\?[\s\S]*적힌 근거[\s\S]*고른 스펙의 12번째 줄에 펼친 스펙 이름이 적혀 있어요[\s\S]*같은 코드 1곳과 이어져 있어요 — sendNotice/)
    assert.match(await a.n(E('usage-report')).innerText(), /change만 같음/)
    assert.match(await a.n(E('usage-report')).getAttribute('aria-label'), /change만 같음/)
    assert.match(await a.n(E('member-roles')).getAttribute('aria-label'), /스펙 구성원 역할, 이름이 적힘, 적힌 근거/)
    if (await a.n(ROOT + '|c').getAttribute('aria-expanded') !== 'true') { await a.n(ROOT + '|c').click(); await a.settle() }
    const ai = 'c:' + C.role + '#canBook', d = await dash(ai); assert.ok(d !== 'none' && d !== g, 'AI 추정의 선은 둘 다와 다르다'); assert.match(await a.n(ai).innerText(), /AI 추정/)
    const at = await a.at()
    await a.page.locator('[data-sg-show="ai"]').click(); assert.equal(await a.n(ai).count(), 0); assert.ok(await a.n('c:' + C.book + '#makeBooking').count())
    await a.page.locator('[data-sg-show="t"]').click(); assert.equal(await a.n(ROOT + '|t').count(), 0); assert.equal(await a.page.locator('[data-sg-show="t"]').getAttribute('aria-pressed'), 'false')
    same(at, await a.at(), '감춘 뒤')
    await a.page.locator('[data-sg-show="ai"]').click(); await a.page.locator('[data-sg-show="t"]').click(); assert.deepEqual(await a.at(), at, '다시 보이면 제자리')
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 스펙 → 요구 → 시험, 못 찾은 것은 「찾지 못함」', async () => {
    const a = await open('tests')
    if (await a.n(ROOT + '|v').getAttribute('aria-expanded') !== 'true') { await a.n(ROOT + '|v').click(); await a.settle() }
    const lost = a.n('n:' + P('room-booking') + '#v'); assert.match(await lost.innerText(), /시험을 찾지 못한 요구 3개/)
    await lost.click(); await a.settle()
    assert.match(await a.side(), /시험이 없다는 뜻은 아니에요/)
    const q0 = Q('빈 시간에 예약한다'); if (!await a.n(q0).count()) { await a.n(ROOT + '|q').click(); await a.settle() }
    assert.match(await a.n(q0).innerText(), /시험 1/)
    await a.n(q0).click(); await a.settle()
    assert.match(await a.side(), /확인하는 시험: 1개/)
    const t = 'v:' + C.t1 + '#E-BK-1 빈 시간에 예약한다'; assert.equal(await a.n(t).count(), 1, '같은 것은 한 번만 그린다')
    const q = Q('되풀이 예약을 만든다'); assert.match(await a.n(q).innerText(), /이어진 시험 못 찾음/); await a.n(q).click(); await a.settle()
    assert.equal(await a.page.locator('[data-sg-cover="none"]').count(), 1)
    assert.ok(!/시험(이)? 없음|시험이 없어요/.test(await a.page.locator('[data-sg]').innerText()), '시험이 없다고 단정하지 않는다')
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 바뀐 범위: 고른 결과를 받아 그리고, 결과가 없으면 짐작하지 않는다', async () => {
    const a = await open('scope'), B = a.page.locator('[data-sg-do="scope"]')
    await B.click(); assert.equal(await B.getAttribute('aria-expanded'), 'true'); await a.page.selectOption('#sgChange', 'open-booking'); await a.settle()
    assert.equal(await B.getAttribute('aria-expanded'), 'false')
    const R = 'r:open-booking', s = await a.page.locator('[data-sg-scope]').innerText()
    assert.match(s, /바뀐 파일 2개[\s\S]*돌릴 시험 2개 \/ 전체 9개[\s\S]*시험을 더 고른 까닭[\s\S]*package\.json\s+빌드 설정[\s\S]*이어진 시험을 못 찾은 파일[\s\S]*use\.md/)
    for (const g of ['c', 'e', 't', 'v']) if (await a.n(R + '|' + g).getAttribute('aria-expanded') !== 'true') { await a.n(R + '|' + g).click(); await a.settle() }
    assert.match(await a.n('v:' + C.t1 + '#').innerText(), /돌릴 시험/); assert.match(await a.n('f:' + C.book).innerText(), /바뀐 곳/); assert.match(await a.n(E('room-booking')).innerText(), /영향 가능/)
    await a.n(E('room-booking')).click(); await a.settle(); const qg = a.n(E('room-booking') + '|q'); if (await qg.getAttribute('aria-expanded') !== 'true') { await qg.click(); await a.settle() }
    assert.match(await a.n(Q('빈 시간에 예약한다')).innerText(), /영향 가능/); assert.ok(await a.page.locator('.sg-n.m-far').count(), '닿지 않는 것은 흐리게')
    const b = await open('scope-link', {}, 'room-booking', mapFiles(), a.so()); assert.equal(await b.page.locator('.sg-n.root').getAttribute('data-sg-n'), R); await b.ctx.close()
    /* 칸이 빠진 결과도 멈추지 않고, 시험 안내에 적힌 테이블은 그렇게 말한다 */
    const f = mapFiles(); delete f.scopes['open-booking'].widened; delete f.scopes['open-booking'].unmatched
    const d = await open('scope-bare', {}, 'room-list', f, 'r:open-booking~'); assert.match(await d.page.locator('[data-sg-scope]').innerText(), /돌릴 시험 2개/); await d.page.locator('[data-sg-do="first"]').click(); await d.settle(); assert.match(await d.n('t:public.rooms').innerText(), /시험 안내에 적힘/); await d.ctx.close()
    /* 도구(affected-tests/1)의 답을 그대로 붙여 넣기 — 바뀐 파일이 { file } 이고, 시험의 자리와 다른 까닭이 따로 적혀 있고, 자료에 없는 설정 파일과 문서도 온다 */
    {
      const e = await open('scope-tool'), S = e.page.locator('[data-sg-do="scope"]'), paste = async (v) => { if (await S.getAttribute('aria-expanded') !== 'true') await S.click(); await e.page.fill('#sgPaste', JSON.stringify(v)); await e.page.locator('[data-sg-do="paste"]').click(); await e.settle() }
      const J = 'shop/src/test/java/notes/BookingTest.java', said = (file) => ({ file, status: 'M', module: null })
      const real = { format: 'affected-tests/1', ok: true, repo: 'notes', selected: 2, all: 9, changed: [C.book, 'package.json', 'docs/use.md'].map(said), code: [], tables: [], specs: [], maven: [],
        tests: [{ test: 'notes.BookingTest', file: J, module: 'shop', code: 'depends', why: '의존', path: [J, C.book], hops: 1, also: [{ code: 'contract', why: '계약 — 정해 둔 계약 시험' }], numbers: [] }, { test: 'notes.DoorTest', file: C.t2, module: 'shop', code: 'door', why: '앱의 문으로 들어감 — mockmvc', path: [C.book], hops: null, also: [], numbers: [] }],
        widened: [{ file: 'package.json', why: '빌드 설정', modules: ['.'], tests: 9 }], unmatched: [{ file: 'docs/use.md', why: '시험이 있는 모듈 밖의 파일' }] }
      for (const [v, m] of [[{ format: 'affected-tests/1', ok: false, repo: 'notes', error: '커밋을 찾지 못했어요: x' }, /고르지 못했다고 나와 있어요. 커밋을 찾지 못했어요: x/], [{ ...real, format: 'affected-tests/2' }, /읽을 수 없는 형식이에요/]]) { await paste(v); assert.match(await e.page.locator('.sg-pick [role="alert"]').innerText(), m) }
      await paste(real)
      assert.match(await e.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 3개[\s\S]*돌릴 시험 2개 \/ 전체 9개/)
      const P0 = 'r:붙여 넣은 범위|'; for (const g of ['c', 'v']) if (await e.n(P0 + g).getAttribute('aria-expanded') !== 'true') { await e.n(P0 + g).click(); await e.settle() }
      assert.match(await e.n('v:' + J + '#').innerText(), /돌릴 시험/); assert.match(await e.n('v:' + C.t2 + '#').innerText(), /돌릴 시험/)
      /* 수집기 시험이 읽는 것과 같은, 도구가 실제로 낸 답 */
      const kept = JSON.parse(fs.readFileSync(new URL('../../collector/tests/fixtures/affected-tests.json', import.meta.url), 'utf8'))
      await paste(kept); assert.match(await e.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 3개[\s\S]*돌릴 시험 7개 \/ 전체 8개[\s\S]*pom\.xml\s+빌드 설정/); await e.page.locator('[data-sg-do="undo"]').click()
      await e.n('v:' + J + '#').click(); await e.settle(); assert.match(await e.page.locator('[data-sg]').innerText(), /계약 — 정해 둔 계약 시험/); assert.ok(!/\[object/.test(await e.page.locator('[data-sg]').innerText()))
      await e.n('f:package.json').click(); await e.settle(); assert.ok(await e.page.locator('[data-sg-err]').isHidden(), '자료에 없는 파일을 눌러도 멈추지 않는다'); await shot(e.page, 'sg-scope-tool-1280.png'); await e.ctx.close()
    }
    /* 붙여 넣기 */
    await B.click(); await a.page.fill('#sgPaste', '{"ok": true}'); await a.page.locator('[data-sg-do="paste"]').click()
    assert.match(await a.page.locator('.sg-pick [role="alert"]').innerText(), /고른 결과가 아니에요/)
    await a.page.fill('#sgPaste', C.role + '\n'); await a.page.locator('[data-sg-do="paste"]').click(); await a.settle()
    assert.match(await a.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 1개[\s\S]*고른 결과가 아직 없어요/)
    /* 도구가 실제로 낸 답을 그대로 붙여 넣는다 — tools/code-graph 의 시험이 이 파일과 도구의 답이 같은지 지킨다 */
    const answer = readFileSync(new URL('../../tools/code-graph/tests/affected-tests-1.json', import.meta.url), 'utf8'), told = JSON.parse(answer)
    const c = await open('scope-tool'); await c.page.locator('[data-sg-do="scope"]').click(); await c.page.fill('#sgPaste', answer); await c.page.locator('[data-sg-do="paste"]').click(); await c.settle()
    assert.match(await c.page.locator('[data-sg-scope]').innerText(), new RegExp('바뀐 파일 ' + told.changed.length + '개[\\s\\S]*돌릴 시험 ' + told.selected + '개'))
    const twice = told.tests.find((t) => t.also.length), TV = 'r:붙여 넣은 범위|v'; if (await c.n(TV).getAttribute('aria-expanded') !== 'true') { await c.n(TV).click(); await c.settle() }
    if (!(await c.n('v:' + twice.file + '#').count())) { await c.n(TV + '|+').click(); await c.settle() }
    await c.n('v:' + twice.file + '#').click(); await c.settle()
    const reasons = await c.page.locator('[data-sg-why]').innerText(); for (const w of [twice.why, ...twice.also]) assert.ok(typeof w === 'string' && reasons.includes(w), JSON.stringify(w) + ' — ' + reasons)      // 까닭이 여럿이면 모두 글로 보인다
    await c.ctx.close()
    /* 범위를 두 번 붙여 넣고 되돌리면 표시와 수도 앞의 것이고, 「처음 그림으로」를 되돌려도 범위가 돌아온다 */
    await B.click(); await a.page.fill('#sgPaste', C.book + '\n' + C.notice + '\n'); await a.page.locator('[data-sg-do="paste"]').click(); await a.settle(); assert.match(await a.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 2개/)
    await a.page.locator('[data-sg-do="undo"]').click(); assert.match(await a.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 1개/)
    await a.page.locator('[data-sg-do="first"]').click(); await a.settle(); await a.page.locator('[data-sg-do="undo"]').click(); assert.match(await a.page.locator('[data-sg-scope]').innerText(), /바뀐 파일 1개/); assert.match(await a.n('r:붙여 넣은 범위').innerText(), /붙여 넣은 범위/)
    const v = a.n('r:붙여 넣은 범위|v'); if (await v.getAttribute('aria-expanded') !== 'true') { await v.click(); await a.settle() }
    assert.match(await a.n('n:#wait').getAttribute('aria-label'), /고른 결과가 아직 없음/)
    await a.page.locator('[data-sg-do="first"]').click(); await a.settle(); assert.equal(await a.page.locator('.sg-n.root').getAttribute('data-sg-n'), ROOT); assert.equal(await a.page.locator('.sg-m').count(), 0)
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 이웃이 아주 많은 스펙은 묶어서 보이고, 이음이 없는 스펙은 그렇게 말한다', async () => {
    const a = await open('many', {}, 'big-catalog'), g = E('big-catalog') + '|q'
    assert.match(await a.n(g).innerText(), /60/)
    if (await a.n(g).getAttribute('aria-expanded') !== 'true') { await a.n(g).click(); await a.settle() }
    assert.match(await a.n(g + '|+').innerText(), /나머지 54개/)
    const had = await a.at(); let left = 54, worst = 0
    while (left) { await a.n(g + '|+').click(); await a.settle(); worst = Math.max(worst, await a.ms()); left -= Math.min(12, left); assert.equal(await a.n(g + '|+').count(), left ? 1 : 0) }
    const all = await a.at(); apart(all); delete had[g + '|+']; same(had, all, '더 펼친 뒤'); assert.equal(await a.page.locator('.sg-n.k-q').count(), 60)
    const ys = Array.from({ length: 60 }, (_, i) => all['q:' + P('big-catalog') + '#설비 ' + (i + 1) + '을 보인다'][1]); assert.deepEqual(ys, ys.slice().sort((p, q) => p - q), '더 펼친 것은 차례대로 아래에')
    took['요구 60개까지(가장 오래)'] = worst
    await shot(a.page, 'sg-many-1280.png'); await a.ctx.close()
    const b = await open('alone', {}, 'lonely-note'); assert.equal(await b.page.locator('[data-sg-n]').count(), 1)
    assert.match(await b.page.locator('[data-sg-alone]').innerText(), /이어진 것을 찾지 못했어요. 관계가 없다는 뜻은 아니에요/); await shot(b.page, 'sg-alone-1280.png'); await b.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 자료를 못 읽으면 읽은 만큼 보이고, 글은 그대로다', async () => {
    const f = mapFiles(); delete f.rel; delete f.scopes
    const a = await open('norel', {}, 'room-booking', f), t0 = Date.now()
    assert.match(await a.page.locator('[data-sg-norel]').innerText(), /아직 준비되지 않았어요/); assert.ok(await a.n(ROOT + '|q').count()); assert.equal(await a.n(ROOT + '|e').count(), 0)
    await a.page.locator('[data-sg-do="scope"]').click(); await a.page.locator('#sgChange').waitFor(); assert.ok(Date.now() - t0 < 4000, '없는 자료를 기다리지 않는다'); await a.ctx.close()
    /* 읽지 못한 것은 「아직 없음」이나 「이음 없음」으로 보이지 않는다 */
    const spoil = (x, name) => { const t = x.st.book['아키텍처 notes'], had = t.filter((r) => r[0] === name).map((r) => [r, r[3]]); had.forEach(([r]) => { r[3] = 'AAAA' }); return () => had.forEach(([r, v]) => { r[3] = v }) }
    for (const [name, press] of [['rel', null], ['symbols', 'c:' + C.book + '#makeBooking'], ['erd', 't:public.bookings']]) {
      const e = await open('bad-' + name, {}, 'room-booking', mapFiles(), null), fix = spoil(e, name)
      await e.page.locator('[data-sx-tab="m"]').click(); await e.n(ROOT).waitFor(); await e.settle()
      if (press) { const k = ROOT + '|' + press[0]; if (await e.n(k).getAttribute('aria-expanded') !== 'true') { await e.n(k).click(); await e.settle() } await e.n(press).click(); await e.settle(); assert.equal(await e.n(press + '|e').count() + await e.n(press + '|q').count(), 0, name + ' 를 못 읽으면 일부만 펼치지 않는다') }
      assert.match(await e.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/, name); assert.equal(await e.page.locator('[data-sg-norel]').count(), 0); assert.ok(await e.n(ROOT + '|q').count(), '읽은 만큼은 보인다')
      fix(); await e.page.locator('[data-sg-retry]').click(); await e.settle(); assert.ok(await e.page.locator('[data-sg-err]').isHidden(), name + ' 를 다시 읽음')
      assert.ok(await e.n(press ? press + (name === 'erd' ? '|t' : '|c') : ROOT + '|e').count(), name + ' 의 이음이 나옴'); await e.ctx.close()
    }
    for (const name of ['trace', 'groups']) {       // 요구의 이음 · AI 추정을 못 읽은 것도 「시험 못 찾음」으로만 보이지 않는다
      let fix; const e = await open('bad-' + name, {}, 'room-booking', mapFiles(), '', (x) => { fix = spoil(x, name) })
      assert.match(await e.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/, name); fix(); await e.page.locator('[data-sg-retry]').click()
      await e.page.waitForFunction(() => { const y = document.querySelector('[data-sg-err]'); return y && y.hidden }); await e.settle(); assert.match(await e.n(Q('예약을 취소한다')).innerText(), /AI 추정/); await e.ctx.close()
    }
    /* 고른 시험(scopes)을 못 읽은 것은 「고른 결과 없음」이 아니다 — 고르는 자리와 주소로 여는 길 */
    {
      let fix; const e = await open('bad-scopes', {}, 'room-booking', mapFiles(), '', (x) => { fix = spoil(x, 'scopes') })
      await e.page.locator('[data-sg-do="scope"]').click(); await e.page.locator('[data-sg-noscope]').waitFor(); assert.match(await e.page.locator('[data-sg-noscope]').innerText(), /읽지 못했어요/)
      const kinds = () => e.page.locator('#sgChange optgroup').evaluateAll((l) => l.map((n) => n.label)); assert.ok(!(await kinds()).some((t) => /결과 없는/.test(t)))
      await e.page.selectOption('#sgChange', 'open-booking'); await e.page.locator('[data-sg-retry]').waitFor(); await e.settle(); assert.equal(await e.page.locator('.sg-n.root').getAttribute('data-sg-n'), ROOT, '못 읽은 채로는 범위를 그리지 않는다'); assert.ok(!/아직 없어/.test(await e.page.locator('[data-sg]').innerText()))
      fix(); await e.page.locator('[data-sg-retry]').click(); await e.page.locator('.sg-n.root[data-sg-n="r:open-booking"]').waitFor(); await e.settle(); assert.match(await e.page.locator('[data-sg-scope]').innerText(), /돌릴 시험 2개/); await e.ctx.close()
      const e2 = await open('bad-scopes-again', {}, 'room-booking', mapFiles(), '', (x) => { fix = spoil(x, 'scopes') }); await e2.page.locator('[data-sg-do="scope"]').click(); await e2.page.locator('[data-sg-noscope]').waitFor()
      fix(); await e2.page.locator('[data-sg-do="rescope"]').click(); await e2.page.locator('#sgChange optgroup[label="돌릴 시험을 고른 change"]').waitFor({ state: 'attached' }); assert.equal(await e2.page.locator('[data-sg-noscope]').count(), 0); await e2.ctx.close()
      for (const name of ['rel', 'core']) {         // 범위 주소로 열 때 다른 자료를 못 읽어도 「다시 읽기」는 범위로 돌아간다
        const d = await open('bad-link-' + name, {}, 'room-booking', mapFiles(), 'r:open-booking', (x) => { fix = spoil(x, name) }); assert.match(await d.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/, name)
        fix(); await d.page.locator('[data-sg-retry]').click(); await d.page.locator('.sg-n.root[data-sg-n="r:open-booking"]').waitFor(); await d.settle(); assert.ok(await d.page.locator('[data-sg-err]').isHidden(), name); await d.ctx.close()
      }
      const b = await open('bad-scopes-link', {}, 'room-booking', mapFiles(), 'r:open-booking', (x) => { fix = spoil(x, 'scopes') })
      assert.equal(await b.page.locator('.sg-n.root').getAttribute('data-sg-n'), ROOT); assert.match(await b.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/)
      fix(); await b.page.locator('[data-sg-retry]').click(); await b.page.locator('.sg-n.root[data-sg-n="r:open-booking"]').waitFor(); await b.settle(); assert.ok(await b.page.locator('[data-sg-err]').isHidden()); assert.match(await b.page.locator('[data-sg-scope]').innerText(), /돌릴 시험 2개/); await b.ctx.close()
    }
    {
      const e = await open('nostart', {}, 'room-booking', mapFiles(), 'r:no-such-change'); assert.match(await e.page.locator('[data-sg-nostart]').innerText(), /시작할 곳이 없어요/); assert.equal(await e.page.locator('[data-sg-retry]').count(), 0); assert.equal(await e.page.locator('.sg-n.root').getAttribute('data-sg-n'), ROOT); await e.ctx.close()
      const d = await open('bad-core-link', {}, 'room-booking', mapFiles(), null), fix = spoil(d, 'core')      // 첫 그림을 못 그렸어도 「처음 그림으로」와 되돌리기가 멈추지 않는다
      await d.page.goto('https://www.example.com/factory/?space=specs&sr=notes&sn=' + encodeURIComponent('m:' + P('room-booking')) + '&so=' + encodeURIComponent('t:public.bookings')); await d.page.locator('[data-sg-retry]').waitFor()
      fix(); await d.page.locator('[data-sg-do="first"]').click(); await d.n(ROOT + '|q').waitFor(); await d.settle(); assert.ok(await d.page.locator('[data-sg-do="undo"]').isDisabled()); await d.ctx.close()
    }
    /* 가운데로 옮길 때 못 읽은 것도 말하고, 되돌리면 앞의 그림과 함께 알림도 돌아간다 */
    {
      const e = await open('bad-center'), fix = spoil(e, 'erd'), T1 = 't:public.bookings'
      if (await e.n(ROOT + '|t').getAttribute('aria-expanded') !== 'true') { await e.n(ROOT + '|t').click(); await e.settle() }
      await e.n(T1).click(); await e.settle(); await e.page.locator('[data-sg-side] [data-sg-do="center"]').click(); await e.page.locator(`.sg-n.root[data-sg-n="${T1}"]`).waitFor(); await e.settle()
      assert.match(await e.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/); assert.equal(await e.n(T1 + '|t').count(), 0)
      await e.page.locator('[data-sg-do="undo"]').click(); await e.n(ROOT + '|q').waitFor(); await e.page.waitForFunction(() => document.querySelector('[data-sg-err]').hidden)
      await e.page.locator('[data-sg-side] [data-sg-do="center"]').click(); await e.page.locator(`.sg-n.root[data-sg-n="${T1}"]`).waitFor(); await e.settle(); fix()
      await e.page.locator('[data-sg-retry]').click(); await e.n(T1 + '|t').waitFor(); await e.settle(); assert.ok(await e.page.locator('[data-sg-err]').isHidden()); await e.ctx.close()
    }
    const g = mapFiles(), core = g.core; delete g.core
    const b = await open('nocore', {}, 'room-booking', g)
    if (await b.n(ROOT + '|c').getAttribute('aria-expanded') !== 'true') { await b.n(ROOT + '|c').click(); await b.settle() }
    const had = await b.at(); await b.n('c:' + C.book + '#makeBooking').click()
    await b.page.locator('[data-sg-retry]').waitFor({ timeout: 20000 }); assert.match(await b.page.locator('[data-sg-err]').innerText(), /이어진 자료를 읽지 못했어요/); assert.deepEqual(await b.at(), had, '그림은 그대로')
    b.st.book['아키텍처 notes'] = pack({ ...g, core }, 300); await b.page.waitForTimeout(10); await b.page.evaluate(() => { const n = Date.now; Date.now = () => n() + 61000 })
    await b.page.locator('[data-sg-retry]').click(); await b.n('c:' + C.book + '#makeBooking|t').waitFor(); assert.ok(await b.page.locator('[data-sg-err]').isHidden()); await b.ctx.close()
    const c = await open('nolib', {}, 'room-booking', mapFiles(), null); let cut = true
    await c.ctx.route(/specgraph\.js/, (r) => (cut ? r.abort() : r.fallback()))
    await c.page.locator('[data-sx-tab="m"]').click(); await c.page.locator('[data-sx-graph-retry]').waitFor(); await c.page.locator('[data-sx-tab="b"]').click(); await c.page.locator('.sx-doc').waitFor()
    cut = false; await c.page.locator('[data-sx-tab="m"]').click(); await c.n(ROOT).waitFor(); await c.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 모르는 종류의 것이나 이음이 자료에 와도 깨지지 않는다', async () => {
    const f = mapFiles(); f.rel.pairs[1][3].push(['z', 1, 'why/note-7']); f.rel.pairs.push([0, 7, 0.1, [['z', 1, 'why/note-7']]]); f.rel.notes = [['why/note-7', 0]]; f.trace.links.push([0, 3, -1, 2, 9, ''])
    const a = await open('later', {}, 'room-booking', f), n = a.n(E('lonely-note')); await n.waitFor()
    assert.equal(await a.page.locator('[data-sg-err]').isHidden(), true); assert.match(await n.innerText(), /모르는 근거/); assert.ok(!/undefined|적힌 근거|change만 같음/.test(await n.getAttribute('aria-label')), '모르는 근거를 적힌 근거로 말하지 않는다')
    assert.match(await a.n(E('booking-notice')).getAttribute('aria-label'), /적힌 근거/)
    await n.click(); await a.settle(); assert.match(await a.side(), /새로운 종류의 근거/)
    const q = a.n(Q('되풀이 예약을 만든다')); await q.click(); await a.settle(); assert.ok(!/undefined/.test(await a.page.locator('[data-sg]').innerText())); apart(await a.at()); await a.ctx.close()
    const b = await open('later-link', {}, 'room-booking', f, 'w:why/note-7~~>w:why/note-7~>' + E('booking-notice')); assert.equal(await b.page.locator('.sg-n.root').getAttribute('data-sg-n'), ROOT); assert.equal(await b.n(E('booking-notice')).getAttribute('aria-expanded'), 'true'); await b.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 글쇠로 펼치고 옮겨 다닌다', async () => {
    const a = await open('keys'), K = (k) => a.page.keyboard.press(k), on = () => a.page.evaluate(() => (document.activeElement.dataset || {}).sgN)
    assert.equal(await a.page.locator('[role="tree"] [role="treeitem"][tabindex="0"]').count(), 1)
    await a.n(ROOT).focus(); await K('ArrowRight'); assert.equal((await on()).split('|')[0], ROOT)
    await K('End'); await K('Home'); assert.equal(await on(), ROOT)
    for (let i = 0; i < 40 && await on() !== E('calendar-sync'); i++) await K('ArrowDown')
    assert.equal(await on(), E('calendar-sync')); const n = Object.keys(await a.at()).length
    await K('Enter'); await a.settle(); assert.equal(await a.n(E('calendar-sync')).getAttribute('aria-expanded'), 'true'); assert.ok(Object.keys(await a.at()).length > n); assert.equal(await on(), E('calendar-sync'))
    assert.match(await a.page.locator('[data-sg-say]').innerText(), /달력 맞추기에서 \d+개를 펼쳤어요/)
    await K('ArrowRight'); assert.match(await on(), /calendar-sync\/spec\.md\|/); await K('ArrowLeft'); await a.settle(); if (await on() !== E('calendar-sync')) { await K('ArrowLeft'); await a.settle() }
    assert.equal(await on(), E('calendar-sync')); await K('ArrowLeft'); await a.settle(); assert.equal(await a.n(E('calendar-sync')).getAttribute('aria-expanded'), 'false')
    await a.ctx.close()
  })

  await check('(v1.45) 관계 그림 — 사진(PC · 390, 밝게 · 어둡게)과 누를 자리', async () => {
    for (const dark of [false, true]) {
      const c = { colorScheme: dark ? 'dark' : 'light' }, k = dark ? '-dark' : '', a = await open('mock' + k, c)
      await shot(a.page, 'sg-first-1280' + k + '.png', true)
      await a.n(E('calendar-sync')).click(); await a.settle(); await a.page.waitForTimeout(400)
      await shot(a.page, 'sg-open-1280' + k + '.png', true)
      await a.page.locator('[data-sg-do="scope"]').click(); await a.page.selectOption('#sgChange', 'open-booking'); await a.settle()
      await shot(a.page, 'sg-scope-1280' + k + '.png', true); await noOverflow(a.page, 'sg-1280' + k)
      await a.ctx.close()
      const m = await open('mock-390' + k, { ...c, viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true })
      await noOverflow(m.page, 'sg-390' + k); await shot(m.page, 'sg-first-390' + k + '.png', true)
      if (await m.n(ROOT + '|q').getAttribute('aria-expanded') !== 'true') { await m.n(ROOT + '|q').tap(); await m.settle() }
      const wide = await m.page.evaluate(() => { const r = (q) => document.querySelector(q).getBoundingClientRect(); return [r('.sx-top').right, r('[data-sg-view]').right, r('[data-sg-side]').right].map(Math.round) }); assert.ok(wide[1] <= wide[0] && wide[2] <= wide[0], '그림이 옆 여백을 넘지 않는다 ' + wide)
      const had = await m.at(); await m.n(Q('겹치는 예약을 막는다')).tap(); await m.settle(); await m.page.waitForTimeout(400); same(had, await m.at(), '390 에서 펼친 뒤'); apart(await m.at())
      await shot(m.page, 'sg-open-390' + k + '.png', true); await noOverflow(m.page, 'sg-390-open' + k)
      const small = await m.page.$$eval('[data-sg] button, .sg-n:not(.k-more) ', (n) => n.filter((y) => y.offsetHeight && y.offsetHeight < 28).map((y) => y.textContent)); assert.deepEqual(small, [], '누를 자리')
      await m.ctx.close()
    }
    console.log('    펼치는 데 걸린 시간(ms, 가짜 시트 응답 60ms 포함) ' + JSON.stringify(took))
  })
}
