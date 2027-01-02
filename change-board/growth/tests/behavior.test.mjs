import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { journeyOf, spotsOf } from '../behavior.mjs'
import { makePractice } from '../practice.mjs'
import { buildReport } from '../report.mjs'
import { readScreens } from '../screens.mjs'
import { done, plan, row, saw } from './helpers.mjs'

const MINUTE = 60 * 1000
const on = (...rows) => rows.map((r) => ({ day: '2026-12-20', row: r }))
const opened = (n, page, at = 0, more = {}) => row('scroll', n, { page, at, depth: 60, rows: 26, ...more })
const full = (entries, p = plan()) => buildReport({ plan: p, source: 'practice', entries, dropped: { unknownName: 0, tooMany: 0 }, oldest: null, full: true })
const practice = (p = plan()) => { const { days, truth } = makePractice({ plan: p, people: 2400, seed: 7, from: '2026-12-19', days: 14 }); return { truth, entries: [...days].flatMap(([day, rows]) => rows.map((r) => ({ day, row: r }))) } }

test('단계는 앞 단계를 모두 지난 사람만 센다', () => {
  const r = full(on(opened(1, 'home'), opened(1, 'signup'), done(1), opened(2, 'home'), opened(2, 'signup'), opened(3, 'home'), opened(4, 'signup'), done(4)))
  assert.deepEqual(r.path.map((s) => [s.id, s.visitors]), [['home', 3], ['signup', 2], ['signup-done', 1], ['first-plant', 0]])
})

test('단계의 수는 에이전트가 읽는 항목의 수와 같다', () => {
  const r = full(practice().entries), f = r.findings.find((x) => x.ref === 'home>signup')
  assert.deepEqual([f.numbers.from, f.numbers.to], r.path.slice(0, 2).map((s) => s.visitors))
})

test('동선 — 차례대로 잇고, 같은 화면을 다시 열면 한 걸음, 30분이 비면 새 방문이다', () => {
  const j = journeyOf(plan(), on(
    opened(1, 'home', 0, { from: 'site-blog.3' }), opened(1, 'home', MINUTE), opened(1, 'signup', 2 * MINUTE), { ...done(1), at: 3 * MINUTE }, opened(1, 'board', 3 * MINUTE),
    opened(2, 'home', 0, { from: 'nowhere' }), opened(2, 'signup', MINUTE), opened(2, 'home', 2 * MINUTE), opened(2, 'home', 40 * MINUTE),
  ))
  assert.equal(j.visits, 3)
  assert.deepEqual(j.routes.map((r) => r.steps.join(' ')).sort(), ['page:home left', 'page:home page:signup goal:signup-done', 'page:home page:signup page:home left'])
  assert.deepEqual(j.edges.filter((e) => e.at === 0).map((e) => [e.from, e.visits]), [['from:other', 2], ['from:site-blog', 1]])
})

test('동선 — 세 걸음 뒤는 묶고, 걸음마다 들어온 수와 나간 수가 같다', () => {
  const long = ['home', 'signup', 'home', 'signup', 'home'].map((p, i) => opened(1, p, i * MINUTE))
  assert.deepEqual(journeyOf(plan(), on(...long)).routes[0].steps.at(-1), 'more')
  const { visits, edges } = journeyOf(plan(), practice().entries), sum = (all) => all.reduce((n, e) => n + e.visits, 0)
  assert.equal(sum(edges.filter((e) => e.at === 0)), visits)
  assert.equal(sum(edges.filter((e) => ['left', 'more', 'goal:signup-done'].includes(e.to))), visits)
  for (const at of [1, 2, 3]) for (const key of new Set(edges.filter((e) => e.at === at).map((e) => e.from))) {
    assert.equal(sum(edges.filter((e) => e.at === at - 1 && e.to === key)), sum(edges.filter((e) => e.at === at && e.from === key)), `${at} ${key}`)
  }
})

test('누른 자리 — 창마다 자리가 달라도 그것 안의 같은 곳이면 같은 점이 된다', () => {
  const at = (n, box, cell) => [opened(n, 'home', 0, { boxes: { 'home-start': box } }), row('click', n, { page: 'home', cell, target: 'home-start' })]
  const s = spotsOf(plan(), on(...at(1, [-14, 10, 4, 1], '-13,10'), ...at(2, [-8, 20, 4, 1], '-7,20'), ...at(3, [-8, 20, 4, 1], '30,2'), row('click', 1, { page: 'home', cell: '3,4', target: 'other' }))).get('home desktop')
  assert.deepEqual(s.places, [
    { on: 'home-start', visitors: 3, clicks: 3, at: [[38, 50, 2], [100, 0, 1]] }, // 벗어난 것은 그것의 가장자리로
    { on: 'other', visitors: 1, clicks: 1, at: [[3, 4, 1]] },
  ])
})

test('누른 자리 — 시험하는 화면은 새 화면(B)을 본 사람을 빼고, 다른 화면에서는 빼지 않는다', () => {
  const press = (n, page, target) => row('click', n, { page, cell: '0,0', target })
  const s = spotsOf(plan(), on(press(1, 'home', 'home-start'), press(2, 'home', 'home-start'), press(1, 'signup', 'signup-submit'), press(2, 'signup', 'signup-next'), saw(1, 'A'), saw(2, 'B')))
  assert.equal(s.get('home desktop').visitors, 2)
  assert.deepEqual(s.get('signup desktop').places.map((p) => p.on), ['signup-submit'])
  const all = spotsOf(plan(), practice().entries)
  for (const key of ['signup desktop', 'signup phone']) assert.ok(!all.get(key).places.some((p) => p.on === 'signup-next'), key) // 「다음」은 B 에만 있다
})

test('누른 자리 — 시험을 끝낸 화면은 A 와 B 를 본 사람을 나누지 않는다', () => {
  const press = (n, target) => row('click', n, { page: 'signup', cell: '0,0', target }), stopped = plan()
  stopped.experiments[0].state = 'stopped'
  const s = spotsOf(stopped, on(saw(1, 'A'), press(1, 'signup-submit'), saw(2, 'B'), press(2, 'signup-next'), press(3, 'signup-next'))).get('signup desktop')
  assert.deepEqual([s.visitors, s.places.map((p) => [p.on, p.visitors])], [3, [['signup-next', 2], ['signup-submit', 1]]])
})

test('그림에 쓸 것에는 방문자 번호가 없고, 에이전트가 읽는 보고서에는 그림에 쓸 것이 없다', () => {
  const { entries } = practice(), text = JSON.stringify(full(entries))
  for (const id of new Set(entries.slice(0, 500).map((e) => e.row.visitor))) assert.ok(!text.includes(id))
  const small = buildReport({ plan: plan(), source: 'practice', entries, dropped: { unknownName: 0, tooMany: 0 }, oldest: null })
  assert.ok(!('path' in small) && !('journey' in small) && !('spots' in small.pages[0].maps[0]))
})

// ── 바탕이 될 제품 화면 ─────────────────────────────────
async function product(t, answer) {
  const asked = [], server = createServer((req, res) => { asked.push(req); answer(req, res) })
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok))
  t.after(() => { server.closeAllConnections(); server.close() })
  return { asked, url: `http://127.0.0.1:${server.address().port}` }
}
const html = (res, text) => res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(text)

test('제품 화면 — CSS 와 그림을 안에 넣고 스크립트는 뺀다. 로그인이 필요한 화면은 건너뛴다', async (t) => {
  const { asked, url } = await product(t, (req, res) => {
    if (req.url === '/app.css') return res.writeHead(200, { 'content-type': 'text/css' }).end('.go{color:red}</style><script>bad()</script>')
    if (req.url === '/mark.svg') return res.writeHead(200, { 'content-type': 'image/svg+xml' }).end('<svg/>')
    if (req.url === '/board') return res.writeHead(303, { location: '/login' }).end()
    if (req.url === '/') return html(res, `<head><base href="http://example.invalid/"><link rel="stylesheet" href="/app.css"><link rel="stylesheet" href="http://example.invalid/far.css"><script>bad()</script></head>
      <body onload="bad()"><img src="/mark.svg" onerror=bad()><img src="http://example.invalid/far.png"><a data-growth="home-start">시작 $& $1</a><script src="/x.js"></script></body>`)
    return html(res, '<p>다른 프로그램의 화면</p>')
  })
  const found = await readScreens(plan(), url)
  assert.deepEqual(Object.keys(found), ['home']) // 가입 화면에는 있어야 할 이름이 없었고, 당번표는 로그인으로 보냈다
  assert.match(found.home, /<style>\.go\{color:red\}/)
  assert.match(found.home, /src="data:image\/svg\+xml;base64,/)
  assert.ok(found.home.includes('시작 $& $1'))
  assert.ok(!/bad\(|<script|example\.invalid|onerror|onload/.test(found.home.replace('<script>bad()</script></style>', '')), found.home)
  assert.ok(asked.every((r) => r.method === 'GET' && !r.headers.cookie))
})

test('제품이 꺼져 있으면 빈 것을 낸다', async () => assert.deepEqual(await readScreens(plan(), 'http://127.0.0.1:1'), {}))
