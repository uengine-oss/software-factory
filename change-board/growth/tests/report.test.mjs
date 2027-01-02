import test from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync, spawn } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { makePractice } from '../practice.mjs'
import { buildReport } from '../report.mjs'
import { dayOf, openStore, shiftDay } from '../store.mjs'
import { CONTRACTS, GROWTH, ORIGIN, PLANS, checkContract, done, everything, folder, plan, row, saw } from './helpers.mjs'

const FROM = '2026-12-19'
const report = (entries, more = {}) => buildReport({ plan: plan(), source: 'real', entries, dropped: { unknownName: 0, tooMany: 0 }, oldest: entries[0]?.day ?? null, ...more })
const made = (o = {}) => { const { days, truth } = makePractice({ plan: plan(), people: 2400, seed: 7, from: FROM, days: 14, ...o }); return { truth, entries: [...days].flatMap(([day, rows]) => rows.map((r) => ({ day, row: r }))) } }
const on = (day, ...rows) => rows.map((r) => ({ day, row: r }))

test('정해 둔 참값을 그대로 되읽는다', () => {
  for (const [app, seed] of [['service', 7], ['service', 1], ['service', 99], ['site', 7]]) {
    const p = plan(app), { truth, entries } = made({ plan: p, seed }), r = report(entries, { plan: p, source: 'practice', full: true })
    assert.equal(r.visitors, truth.visitors)
    for (const e of r.experiments) {
      const [a, b] = e.variants, t = truth.experiments[e.id]
      assert.deepEqual({ A: { seen: a.seen, done: a.done }, B: { seen: b.seen, done: b.done }, ...e.excluded }, t)
    }
    for (const s of r.funnel) assert.equal(s.visitors, (s.step === 'page' ? truth.pages : truth.goals)[s.id], `${app} ${seed} ${s.id}`)
    const sum = (key) => r.pages.flatMap((x) => x.maps).flatMap((m) => m[key]).reduce((n, c) => n + c[2], 0)
    assert.equal(sum('clicks'), truth.clicks)
    assert.equal(sum('moves'), truth.moves)
  }
})

test('예시 보고서와 같은 꼴이다 — 이름의 차례까지, 기록이 없어도', (t) => {
  const example = JSON.parse(readFileSync(join(CONTRACTS, 'examples/growth-report.json'), 'utf8')), dir = folder(t)
  const r = report(made().entries, { source: 'practice' })
  for (const [mine, theirs] of [[r, example], [r.findings[0], example.findings[0]], [r.experiments[0], example.experiments[0]], [r.pages[0], example.pages[0]], [r.pages[0].elements[0], example.pages[0].elements[0]], [r.pages[0].maps[0], example.pages[0].maps[0]], [r.channels[0], example.channels[0]], [r.funnel[0], example.funnel[0]]]) assert.deepEqual(Object.keys(mine), Object.keys(theirs))
  assert.deepEqual(r.findings[0].numbers && Object.keys(r.findings[0].numbers), Object.keys(example.findings[0].numbers))
  assert.deepEqual(r.funnel.map((s) => s.id), example.funnel.map((s) => s.id))
  checkContract(dir, 'practice.json', r)
  checkContract(dir, 'full.json', report(made().entries, { full: true }))
  checkContract(dir, 'site.json', report(made({ plan: plan('site') }).entries, { plan: plan('site') }))
  checkContract(dir, 'empty.json', report([]))
  assert.equal(r.pages[0].maps[0].moves.length, 5)
  assert.ok(report(made().entries, { full: true }).pages[0].maps[0].moves.length > 20)
})

test('만든 기록의 한 줄 한 줄이 약속의 꼴과 맞다', (t) => {
  checkContract(folder(t), 'rows.jsonl', made({ people: 60 }).entries.map((e) => e.row))
})

test('세는 규칙 — 두 번 마침 · 두 안을 다 봄 · 보기 전에 마침', () => {
  const e = report([
    ...on('2026-12-20', saw(1, 'A'), saw(1, 'A'), done(1), done(1)),
    ...on('2026-12-20', done(2), saw(2, 'B'), done(2)),
    ...on('2026-12-20', saw(3, 'A'), done(3)), ...on('2026-12-21', saw(3, 'B')),
    ...on('2026-12-20', saw(4, 'B')), ...on('2026-12-22', done(4)),
    ...on('2026-12-20', done(5)), // 시험을 보지 않은 사람
    ...on('2026-12-20', saw(6, 'B')),
  ]).experiments[0]
  assert.deepEqual(e.variants.map((v) => [v.seen, v.done]), [[1, 1], [2, 1]])
  assert.deepEqual(e.excluded, { sawBoth: 1, goalBeforeSeen: 1 })
  assert.equal(e.days, 2)
})

test('시작한 날보다 앞선 기록은 그 시험에서 세지 않는다', () => {
  const e = report([...on('2026-12-18', saw(1, 'A'), done(1)), ...on('2026-12-19', saw(2, 'A'))]).experiments[0]
  assert.deepEqual([e.variants[0].seen, e.variants[0].done, e.days], [1, 0, 1])
})

// 한 안에 seen 명씩, B 가 훨씬 많이 마친 기록을 여러 날에 걸쳐
const lopsided = (seen, days) => Array.from({ length: days }, (_, d) => on(shiftDay(FROM, d), ...Array.from({ length: seen * 2 }, (_, i) => i).filter((i) => i % days === d)
  .flatMap((i) => [saw(i, i < seen ? 'A' : 'B'), ...((i < seen ? i % 10 < 1 : i % 10 < 6) ? [done(i)] : [])]))).flat()

test('정한 수의 99%까지는 아직 모름이고, 비율과 이긴 쪽이 어디에도 없다', () => {
  for (const [seen, days] of [[1, 1], [20, 7], [300, 14], [569, 14], [574, 14], [575, 6], [2000, 6]]) {
    const r = report(lopsided(seen, days)), f = r.findings[0]
    assert.equal(f.verdict, 'unknown', `${seen}명 ${days}일`)
    assert.deepEqual(Object.keys(f.numbers), ['aSeen', 'aDone', 'bSeen', 'bDone', 'perVariant'])
    assert.ok(!/%|높|낮|나아/.test(f.text), f.text)
    assert.deepEqual(f.need, { perVariant: Math.max(0, 575 - seen), days: Math.max(0, 7 - days) })
    assert.ok(!r.findings.some((x) => x.verdict === 'higher' || x.verdict === 'lower'))
  }
  assert.equal(report(lopsided(575, 7)).findings[0].verdict, 'higher')
})

test('판단하기 전에 끝낸 시험은 더 필요하다고 하지 않고, 결론을 내지 않은 이유를 말한다', () => {
  const stopped = plan(); stopped.experiments[0].state = 'stopped'
  const f = report(lopsided(300, 5), { plan: stopped }).findings[0]
  assert.deepEqual([f.verdict, f.need], ['unknown', null])
  assert.match(f.text, /끝낸 시험.*300명.*300명.*5일치.*575명 이상, 7일 이상.*결론을 내지 않았어요/)
  assert.ok(!/%|아직 모름|필요/.test(f.text), f.text)
  assert.equal(report(lopsided(575, 7), { plan: stopped }).findings[0].verdict, 'higher') // 끝내기 전에 모두 채웠으면 결론을 낸다
})

test('두 안을 본 사람이 반반에서 크게 벗어나면 판정하지 않는다', () => {
  const r = report(lopsided(900, 10).filter(({ row: x }) => Number(x.visitor.slice(-12)) % 3 || Number(x.visitor.slice(-12)) < 900))
  assert.equal(r.findings[0].verdict, 'broken-split')
  assert.ok(!('aRate' in r.findings[0].numbers))
})

test('100명이 안 되는 자리와 온 곳은 항목으로 내지 않는다', () => {
  const few = (n) => on(FROM, ...Array.from({ length: n }, (_, i) => [row('scroll', i, { page: 'home', depth: 50, rows: 26, boxes: { 'home-start-end': [-14, 21, 4, 1] }, from: i % 2 ? 'site-blog.3' : 'site-home' }), row('click', i, { page: 'home', cell: '1,5', target: 'home-roster' })]).flat())
  assert.deepEqual(report(few(99)).findings.map((f) => f.kind), ['experiment'])
  const many = report(few(200))
  assert.deepEqual(many.findings.map((f) => f.ref), ['signup-steps', 'home:home-roster', 'home:home-start-end', 'home>signup', 'site-home'])
  assert.ok(many.findings.some((f) => f.ref === 'home:home-roster' && f.numbers.clicked === 200))
  assert.ok(many.findings.some((f) => f.ref === 'home:home-start-end' && f.numbers.reached === 0))
  assert.equal(many.findings.filter((f) => f.kind === 'channel').length, 1)
})

test('목표를 마친 뒤에 들른 온 곳에는 공을 돌리지 않는다', () => {
  const r = report(on(FROM, done(1), row('scroll', 1, { page: 'home', depth: 9, from: 'site-blog.3' }), row('scroll', 2, { page: 'home', depth: 9, from: 'site-blog.3' }), done(2), row('scroll', 2, { page: 'home', depth: 9, from: 'site-news' })))
  assert.deepEqual(r.channels.map((c) => [c.id, c.visitors, c.done]), [['site-blog', 1, 1], ['other', 1, 1]])
})

// ── 명령 ────────────────────────────────────────────
const run = (...args) => JSON.parse(execFileSync(process.execPath, [join(GROWTH, 'growth.mjs'), ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }))
const refuses = (...args) => { try { run(...args); return false } catch (e) { return e.status === 2 && !/ at /.test(e.stderr) } }

test('연습용과 실제는 섞이지 않는다', (t) => {
  const state = folder(t), at = ['--app', 'service', '--state', state, '--plan', `service=${PLANS.service}`]
  const { truth } = run('practice', ...at, '--people', '300')
  assert.equal(run('report', ...at).visitors, 0)
  assert.equal(run('report', ...at).source, 'real')
  openStore(state, 'service', 'real').add('2027-01-01', [saw(1, 'A')])
  const practice = run('report', ...at, '--source', 'practice')
  assert.deepEqual([practice.source, practice.visitors, /-practice$/.test(practice.id)], ['practice', truth.visitors, true])
  for (const source of ['both', 'real,practice', 'all', '../real']) assert.ok(refuses('report', ...at, '--source', source), source)
  assert.ok(refuses('practice', ...at, '--source', 'real'))
  assert.ok(refuses('wipe', ...at))
  run('wipe', ...at, '--source', 'practice')
  assert.equal(run('report', ...at, '--source', 'practice').visitors, 0)
  assert.ok(everything(state).includes('2027-01-01.jsonl'))
})

test('같은 씨앗이면 같은 연습용 기록이고, 다시 만들면 덧붙지 않고 바뀐다', (t) => {
  const state = folder(t), at = ['--app', 'service', '--state', state], make = () => run('practice', ...at, '--people', '200', '--seed', '3')
  const first = make(), before = everything(state)
  assert.deepEqual(make(), first)
  assert.equal(everything(state), before)
  assert.notDeepEqual(run('practice', ...at, '--people', '200', '--seed', '4').truth, first.truth)
})

test('씨앗 7 로 만든 2,400명은 판정까지 간다(튜토리얼이 기대는 값)', () => {
  assert.equal(report(made().entries, { source: 'practice' }).findings[0].verdict, 'higher')
})

test('need · judge 와, 사람이 고칠 수 있는 틀림', () => {
  assert.deepEqual(run('need', '--baseline', '0.20', '--lift', '0.07'), { perVariant: 575 })
  assert.equal(run('judge', '--a', '598,122', '--b', '606,164', '--need', '575', '--days', '14').verdict, 'higher')
  assert.deepEqual(run('judge', '--before', '612,104', '--after', '41,9', '--need', '575', '--days', '3').need, { perVariant: 502, days: 4 })
  for (const args of [['judge', '--a', '1', '--b', '2,1', '--need', '5', '--days', '1'], ['need', '--baseline', '2', '--lift', '1'], ['report'], ['report', '--app', 'other'], ['report', '--app', 'service', '--since', '2027-02-31'], ['nope'], ['report', '--wat'], ['serve', '--plan', 'service=/없는/파일', '--origin', 'service=http://127.0.0.1:1'], ['serve', '--plan', `service=${PLANS.service}`]]) assert.ok(refuses(...args), args.join(' '))
})

test('바꾼 뒤의 연습용 기록을 이어 만들고, 그날부터만 읽는다', (t) => {
  const at = ['--app', 'service', '--state', folder(t)], next = dayOf(Date.now())
  run('practice', ...at, '--people', '200')
  const { truth } = run('practice', ...at, '--people', '150', '--from', next, '--seed', '8', '--a', '0.9', '--b', '0.9')
  const after = run('report', ...at, '--source', 'practice', '--since', next)
  assert.deepEqual([after.visitors, after.period.from >= next], [150, true])
  assert.equal(after.funnel.find((s) => s.id === 'signup-done').visitors, truth.goals['signup-done'])
  assert.equal(run('report', ...at, '--source', 'practice').visitors, 350)
})

test('serve 는 이 컴퓨터에서만 듣고, 받은 것을 report 가 읽는다', async (t) => {
  const state = folder(t), child = spawn(process.execPath, [join(GROWTH, 'growth.mjs'), 'serve', '--port', '0', '--state', state, '--plan', `service=${PLANS.service}`, '--origin', `service=${ORIGIN}`], { stdio: ['ignore', 'pipe', 'inherit'] })
  const ended = new Promise((ok) => child.on('exit', ok))
  t.after(async () => { child.kill(); await ended })
  const said = await new Promise((ok) => child.stdout.once('data', (d) => ok(String(d))))
  const url = said.match(/http:\/\/127\.0\.0\.1:\d+/)[0]
  assert.equal((await fetch(url + '/health')).status, 200)
  assert.equal((await fetch(url + '/collect', { method: 'POST', headers: { origin: ORIGIN }, body: JSON.stringify([saw(1, 'A'), done(1)]) })).status, 204)
  const r = run('report', '--app', 'service', '--state', state)
  assert.deepEqual([r.visitors, r.findings[0].numbers.aSeen, r.findings[0].numbers.aDone], [1, 1, 1])
})
