// 보고서 — 기록을 세고 판정해 growth-report/1 한 장으로 만든다. 모델을 부르지 않는다.
//
// 공장의 에이전트는 이것만 읽는다. 그래서 여기 나오는 글은 모두 이 파일과 growth.plan.json 에서만 온다.
// 기록 파일에 무엇이 들어 있든 그 안의 글을 옮겨 적지 않는다(이름은 목록에서 찾아 쓰고, 없으면 세지 않는다).
import { judge, needPerVariant } from './stats.mjs'
import { MAP_CELL, channelOf, pathPages, wellFormed } from './plan.mjs'
import { dayOf, daysBetween } from './store.mjs'
import { journeyOf, pathOf, spotsOf } from './behavior.mjs'

const ENOUGH = 100 // 방문자가 이보다 적은 자리와 온 곳은 항목으로 내지 않는다
const OFTEN = 0.05 // 반응이 없는 자리를 이만큼이 눌렀으면 알린다
const RARELY = 0.25 // 여기까지 내려간 사람이 이보다 적으면 알린다
const TOP = 5

const num = (n) => n.toLocaleString('ko-KR')
const pct = (rate) => (rate * 100).toFixed(1) + '%'
/** 받침이 있으면 을, 없으면 를. */
const object = (word) => `「${word}」${(word.charCodeAt(word.length - 1) - 0xac00) % 28 > 0 ? '을' : '를'}`
const into = (map, key, fresh) => { if (!map.has(key)) map.set(key, fresh()); return map.get(key) }
const plus = (map, key, n = 1) => map.set(key, (map.get(key) ?? 0) + n)
const most = (map) => [...map].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))

// ── 세기 ─────────────────────────────────────────────
// 한 사람은 한 번만 센다. 줄은 적힌 차례대로 읽는다(먼저 본 것과 먼저 마친 것을 가려야 한다).
function count(plan, entries, practice) {
  const pages = new Map(plan.pages.map((p) => [p.id, { people: new Set(), widths: new Map(), elements: new Map(p.elements.map((e) => [e.id, { people: new Set(), clicks: 0, moves: 0 }])) }]))
  const goals = new Map(plan.goals.map((g) => [g.id, new Set()]))
  const tests = new Map(plan.experiments.map((e) => [e.id, { people: new Map(), days: new Set() }]))
  const people = new Map() // 방문자 → 온 곳

  for (const { day, row } of entries) {
    const page = wellFormed(row) && row.type !== 'forget' && pages.get(row.page)
    if (!page) continue
    const who = row.visitor, person = into(people, who, () => ({ channel: null, done: false }))
    page.people.add(who)
    if (row.type === 'scroll' || row.type === 'move' || row.type === 'click') {
      const map = into(page.widths, row.width, () => ({ depth: new Map(), moves: new Map(), clicks: new Map(), rows: new Map(), boxes: new Map() }))
      map.depth.set(who, Math.max(map.depth.get(who) ?? 1, row.depth ?? 1))
      if (row.rows) plus(map.rows, row.rows)
      for (const [name, box] of Object.entries(row.boxes ?? {})) if (page.elements.has(name)) plus(into(map.boxes, name, () => new Map()), JSON.stringify(box))
      for (const [cell, n] of Object.entries(row.cells ?? {})) plus(map.moves, cell, n)
      for (const [name, n] of Object.entries(row.on ?? {})) if (page.elements.has(name)) page.elements.get(name).moves += n
      if (row.type === 'click') {
        plus(map.clicks, row.cell)
        const element = page.elements.get(row.target)
        if (element) { element.clicks += 1; element.people.add(who) }
      }
      // 온 곳은 처음 것 하나. 이미 목표를 마친 뒤에 온 곳에는 공을 돌리지 않는다
      if (row.from && !person.channel && !person.done) person.channel = channelOf(row.from, plan)
    }
    if (row.type === 'exposure') {
      const plan_ = plan.experiments.find((e) => e.id === row.experiment), test = tests.get(row.experiment)
      if (!test || (!practice && day < plan_.startedOn)) continue // 연습용은 시작한 날을 따지지 않는다(지난 날짜로 만들어 낸 것이라)
      const seen = into(test.people, who, () => ({ variant: row.variant, both: false, before: goals.get(plan_.goal).has(who), done: false }))
      if (seen.variant !== row.variant) seen.both = true
      test.days.add(day)
    }
    if (row.type === 'goal' && goals.has(row.goal)) {
      goals.get(row.goal).add(who)
      if (row.goal === plan.primaryGoal) person.done = true
      for (const e of plan.experiments) { const seen = e.goal === row.goal && tests.get(e.id).people.get(who); if (seen) seen.done = true }
    }
  }
  return { pages, goals, tests, people }
}

// ── 시험 ─────────────────────────────────────────────
function experimentOf(plan, e, { people, days }) {
  const fair = [...people.values()].filter((p) => !p.both && !p.before)
  const arm = (id) => { const mine = fair.filter((p) => p.variant === id); return { seen: mine.length, done: mine.filter((p) => p.done).length } }
  return {
    id: e.id, label: e.label, page: e.page, goal: e.goal, state: e.state, startedOn: e.startedOn,
    days: days.size, minDays: e.minDays, perVariant: needPerVariant(e.expected.baseline, e.expected.lift),
    variants: e.variants.map((v) => ({ id: v.id, label: v.label, ...arm(v.id) })),
    excluded: { sawBoth: [...people.values()].filter((p) => p.both).length, goalBeforeSeen: [...people.values()].filter((p) => p.before && !p.both).length },
  }
}
function experimentFinding(plan, e) {
  const [a, b] = ['A', 'B'].map((id) => e.variants.find((v) => v.id === id)), goal = plan.goals.find((g) => g.id === e.goal).label
  const { verdict, numbers, need } = judge(a, b, { perVariant: e.perVariant, minDays: e.minDays, days: e.days }), stopped = e.state === 'stopped'
  const text = {
    unknown: () => stopped ? `판단하기 전에 끝낸 시험이에요. A를 본 사람은 ${num(a.seen)}명, B를 본 사람은 ${num(b.seen)}명이고 기록은 ${e.days}일치예요. 화면마다 ${num(e.perVariant)}명 이상, ${e.minDays}일 이상이라는 기준에 못 미쳐서 결론을 내지 않았어요.` : `아직 모름. A를 본 사람은 ${num(a.seen)}명, B를 본 사람은 ${num(b.seen)}명이에요. 화면마다 ${num(e.perVariant)}명 이상, ${e.minDays}일 이상의 기록이 필요해요.`,
    'broken-split': () => `A를 본 사람은 ${num(a.seen)}명, B를 본 사람은 ${num(b.seen)}명으로, 절반씩 나뉘지 않고 한쪽으로 너무 치우쳤어요. 빠진 기록이 없는지 먼저 확인해야 해요.`,
    higher: () => `「${goal}」 단계까지 간 비율은 「${b.label}」 화면에서 더 높았어요. A ${pct(numbers.aRate)}, B ${pct(numbers.bRate)}예요.`,
    lower: () => `「${goal}」 단계까지 간 비율은 「${a.label}」 화면에서 더 높았어요. A ${pct(numbers.aRate)}, B ${pct(numbers.bRate)}예요.`,
    'no-clear-difference': () => `두 화면에서 「${goal}」 단계까지 간 비율의 차이를 확인하지 못했어요. A ${pct(numbers.aRate)}, B ${pct(numbers.bRate)}예요.`,
  }[verdict]()
  return { kind: 'experiment', ref: e.id, verdict, text, numbers, need: stopped ? null : need, caution: ['동의한 사람만 셌어요.'] } // 끝낸 시험에는 기록이 더 모이지 않는다
}

// ── 화면과 지도 ─────────────────────────────────────────
function mapOf(width, m, full) {
  const cells = (map) => most(map).slice(0, full ? 20000 : TOP).map(([cell, n]) => [...cell.split(',').map(Number), n])
  return {
    width, cellPx: MAP_CELL, rows: most(m.rows)[0]?.[0] ?? 1, visitors: m.depth.size,
    moves: cells(m.moves), clicks: cells(m.clicks),
    reached: Array.from({ length: 10 }, (_, i) => [...m.depth.values()].filter((d) => d > i * 10).length),
    // 창 너비와 시험의 안에 따라 자리가 조금씩 다르다. 가장 많은 사람이 본 자리를 쓴다
    boxes: Object.fromEntries([...m.boxes].map(([name, seen]) => [name, JSON.parse(most(seen)[0][0])])),
  }
}
function pageOf(p, { people, widths, elements }, full) {
  return {
    id: p.id, label: p.label, visitors: people.size,
    elements: p.elements.map((e) => { const n = elements.get(e.id); return { id: e.id, label: e.label, clickable: e.clickable, visitors: n.people.size, clicks: n.clicks, moves: n.moves } })
      .sort((a, b) => b.visitors - a.visitors),
    maps: [...widths].map(([width, m]) => mapOf(width, m, full)).sort((a, b) => b.visitors - a.visitors),
  }
}
function attention(page) {
  const out = [], seen = (ref, text, numbers, caution) => out.push({ kind: 'attention', ref: `${page.id}:${ref}`, verdict: 'seen', text, numbers, need: null, caution: [caution] })
  if (page.visitors >= ENOUGH) {
    for (const e of page.elements.filter((x) => !x.clickable && x.visitors >= page.visitors * OFTEN)) {
      seen(e.id, `「${page.label}」에서 「${e.label}」 자리를 ${num(page.visitors)}명 가운데 ${num(e.visitors)}명이 눌렀어요. 눌러도 반응이 없는 곳이에요.`,
        { visitors: page.visitors, clicked: e.visitors, clicks: e.clicks }, '무엇을 기대하고 눌렀는지는 알 수 없어요.')
    }
  }
  const map = page.maps[0]
  if (map?.visitors >= ENOUGH) {
    for (const e of page.elements.filter((x) => map.boxes[x.id])) {
      const reached = map.reached[Math.min(9, Math.floor(Math.max(0, map.boxes[e.id][1]) / map.rows * 10))]
      if (reached < map.visitors * RARELY) {
        seen(e.id, `「${page.label}」에서 「${e.label}」 자리까지 내려 본 사람은 ${map.width === 'phone' ? '휴대폰으로' : '컴퓨터로'} 본 ${num(map.visitors)}명 가운데 ${num(reached)}명이에요.`,
          { visitors: map.visitors, reached }, '그 위치까지 내려 보지 않은 이유는 알 수 없어요.')
      }
    }
  }
  return out
}

// ── 어디까지 갔나 · 온 곳 ──────────────────────────────────
function steps(plan, n) {
  const tested = plan.experiments.some((e) => e.goal === plan.primaryGoal), path = pathPages(plan)
  const page = (p) => ({ step: 'page', id: p.id, label: p.label, who: n.pages.get(p.id).people })
  const goal = (g) => ({ step: 'goal', id: g.id, label: g.label, who: n.goals.get(g.id) })
  const pages = path.map(page), goals = plan.goals.map(goal)
  // 이어진 화면끼리 견준다. 차례가 정해지지 않은 사이트(시험이 없는 곳)는 첫 화면에서 대표 목표까지만 본다
  const pairs = tested ? pages.slice(1).map((to, i) => [pages[i], to]) : [[pages[0], goals.find((g) => g.id === plan.primaryGoal)]]
  return {
    funnel: [...pages.slice(0, 10 - goals.length), ...goals].map(({ who, ...step }) => ({ ...step, visitors: who.size })),
    findings: pairs.filter(([from]) => from.who.size >= ENOUGH).map(([from, to]) => {
      const both = [...from.who].filter((id) => to.who.has(id)).length
      return {
        kind: 'funnel', ref: `${from.id}>${to.id}`, verdict: 'seen', numbers: { from: from.who.size, to: both }, need: null, caution: [],
        text: `${object(from.label)} 본 ${num(from.who.size)}명 가운데 ${num(both)}명이 ${to.step === 'goal' ? `「${to.label}」 단계까지 갔어요.` : `${object(to.label)} 봤어요.`}`,
      }
    }),
  }
}
function channels(plan, people) {
  const all = new Map(), other = { id: 'other', label: '그 밖', post: null, visitors: 0, done: 0 }
  for (const { channel, done } of people.values()) {
    const c = channel ? into(all, `${channel.id}.${channel.post ?? ''}`, () => ({ id: channel.id, label: plan.channels.find((x) => x.id === channel.id).label, post: channel.post, visitors: 0, done: 0 })) : other
    c.visitors += 1; c.done += done
  }
  const sorted = [...all.values()].sort((a, b) => b.visitors - a.visitors || (a.id + a.post < b.id + b.post ? -1 : 1))
  for (const c of sorted.splice(59)) { other.visitors += c.visitors; other.done += c.done }
  const goal = plan.goals.find((g) => g.id === plan.primaryGoal).label, name = (c) => `「${c.label}」${c.post === null ? '' : ` ${c.post}번 글`}에서 온`
  const [top, ...rest] = sorted.filter((c) => c.visitors >= ENOUGH)
  return {
    channels: other.visitors ? [...sorted, other] : sorted,
    findings: rest.map((c) => ({
      kind: 'channel', ref: c.id + (c.post === null ? '' : '.' + c.post), verdict: 'seen', need: null,
      text: `${name(c)} ${num(c.visitors)}명 가운데 ${num(c.done)}명이 「${goal}」 단계까지 갔어요. ${name(top)} 사람은 ${num(top.visitors)}명 가운데 ${num(top.done)}명이에요.`,
      numbers: { visitors: c.visitors, done: c.done, otherVisitors: top.visitors, otherDone: top.done },
      caution: ['들어온 곳마다 찾아온 사람이 원래 달랐을 수 있어요. 이곳에 홍보해서 늘었다고 단정할 수 없어요.'],
    })),
  }
}

// 2027-01-02T09:05:40+09:00 — 이 컴퓨터의 시간대로
function stamp(now) {
  const off = -now.getTimezoneOffset(), two = (n) => String(Math.trunc(Math.abs(n))).padStart(2, '0')
  return `${dayOf(now)}T${[now.getHours(), now.getMinutes(), now.getSeconds()].map(two).join(':')}${off < 0 ? '-' : '+'}${two(off / 60)}:${two(off % 60)}`
}

/** entries: store.read() 의 결과 · full: 결과 화면이 그릴 것까지 낸다(지도의 칸 모두 · 단계 · 동선 · 누른 자리) */
export function buildReport({ plan, source, entries, dropped, oldest, full = false, now = new Date() }) {
  const n = count(plan, entries, source === 'practice'), made = stamp(now)
  const from = entries[0]?.day ?? dayOf(now), to = entries.at(-1)?.day ?? from
  const experiments = plan.experiments.map((e) => experimentOf(plan, e, n.tests.get(e.id)))
  const pages = plan.pages.filter((p) => n.pages.get(p.id).people.size).map((p) => pageOf(p, n.pages.get(p.id), full))
  const walked = steps(plan, n), came = channels(plan, n.people)
  if (full) {
    const spots = spotsOf(plan, entries)
    for (const p of pages) for (const m of p.maps) m.spots = spots.get(`${p.id} ${m.width}`) ?? { visitors: 0, reached: Array(10).fill(0), places: [] }
  }
  const findings = [...experiments.map((e) => experimentFinding(plan, e)), ...pages.flatMap(attention), ...walked.findings, ...came.findings]
  return {
    v: 'growth-report/1',
    id: `g-${made.slice(0, 16).replace(/[-:]/g, '')}-${plan.app}-${source}`,
    madeAt: made,
    tool: { id: 'growth', version: '1' },
    source, app: plan.app,
    period: { from, to, days: entries.length ? daysBetween(from, to) : 0 },
    scope: 'consented',
    primaryGoal: plan.primaryGoal,
    visitors: n.people.size,
    findings: findings.slice(0, 40).map((f, i) => ({ id: `F${i + 1}`, kind: f.kind, ref: f.ref, verdict: f.verdict, text: f.text, numbers: f.numbers, need: f.need, caution: f.caution })),
    experiments, funnel: walked.funnel, channels: came.channels, pages, dropped,
    retention: { days: plan.retentionDays, oldest },
    ...(full ? { path: pathOf(plan, new Map([...n.pages].map(([id, p]) => [id, p.people])), n.goals), journey: journeyOf(plan, entries) } : {}),
  }
}
