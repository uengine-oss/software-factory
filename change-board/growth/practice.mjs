// 연습용 기록 — 방문자를 지어내 루프가 도는 모습을 미리 본다. 제품이 좋아졌다는 증거가 아니다.
//
// 참값(A 와 B 에서 몇 명이 마치나)을 정해 놓고 만든다. 그래서 보고서가 제대로 세는지도 이것으로 시험한다.
// 같은 씨앗이면 날짜만 다르고 나머지는 같은 기록이 나온다. practice 폴더에만 쓴다(growth.mjs).
import { pathPages } from './plan.mjs'
import { shiftDay } from './store.mjs'

// 씨앗 번호로 되풀이되는 난수(mulberry32)
function dice(seed) {
  let s = Math.imul(seed, 0x9E3779B1) // 이웃한 씨앗끼리 닮지 않게
  const roll = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
  const between = (low, high) => low + Math.floor(roll() * (high - low + 1))
  const near = () => (roll() + roll() + roll()) / 3 // 0~1, 가운데가 많음
  const hex = (n) => Array.from({ length: n }, () => between(0, 15).toString(16)).join('')
  return { roll, chance: (p) => roll() < p, between, near, pick: (all) => all[between(0, all.length - 1)], uuid: () => `${hex(8)}-${hex(4)}-4${hex(3)}-a${hex(3)}-${hex(12)}` }
}

// 실제 화면을 재지 않고 그럴듯한 자리를 정한다 — 왼쪽에 단추, 오른쪽에 그림, 아래로 묶음들. 휴대폰은 한 줄로.
function layout(page, width) {
  const boxes = {}
  let side = -14, down = 14, hero = false
  for (const e of page.elements) {
    if (width === 'phone') { const high = e.clickable ? 1 : 7; boxes[e.id] = [-4, down - 8, 8, high]; down += high + 1; continue }
    if (e.clickable && down === 14) { boxes[e.id] = [side, 10, 4, 1]; side += 4; continue }
    if (e.clickable) { boxes[e.id] = [-14, down - 3, 4, 1]; continue }
    if (!hero) { boxes[e.id] = [-3, 3, 17, 9]; hero = true; continue }
    boxes[e.id] = [-15, down, 30, 9]; down += 10
  }
  return { rows: Math.max(18, down + 2), boxes }
}

/**
 * rates: { a, b } 마치는 비율. 적지 않으면 시험에 적힌 지금 비율과, 거기에 알아볼 차이를 더한 비율.
 * → { days: Map(날짜 → 줄들), truth: 만들면서 센 참값 }
 */
export function makePractice({ plan, people, seed, from, days, rates = {} }) {
  const d = dice(seed), extra = dice(seed + 1000), out = new Map(Array.from({ length: days }, (_, i) => [shiftDay(from, i), []]))
  const running = plan.experiments.filter((e) => e.state === 'running')
  const main = plan.experiments.find((e) => e.goal === plan.primaryGoal), path = pathPages(plan)
  const rate = { A: rates.a ?? main?.expected.baseline ?? 0.2, B: rates.b ?? (rates.a ?? main?.expected.baseline ?? 0.2) + (main?.expected.lift ?? 0) }
  const views = new Map(plan.pages.flatMap((p) => ['desktop', 'phone'].map((w) => [p.id + w, layout(p, w)])))
  const truth = {
    visitors: 0, goals: Object.fromEntries(plan.goals.map((g) => [g.id, 0])), pages: Object.fromEntries(plan.pages.map((p) => [p.id, 0])),
    clicks: 0, moves: 0,
    experiments: Object.fromEntries(running.map((e) => [e.id, { A: { seen: 0, done: 0 }, B: { seen: 0, done: 0 }, sawBoth: 0, goalBeforeSeen: 0 }])),
  }

  for (let i = 0; i < people; i++) {
    const visitor = d.uuid(), first = d.between(0, days - 1), width = d.chance(0.2) ? 'phone' : 'desktop'
    const variant = Object.fromEntries(running.map((e) => [e.id, d.chance(0.5) ? 'A' : 'B']))
    const seenPages = new Set(), did = new Set(), exposed = new Set(), odd = new Map()
    let day, clock
    const arrive = (n) => { day = shiftDay(from, n); const [y, m, dd] = day.split('-').map(Number); clock = new Date(y, m - 1, dd, d.between(8, 21), d.between(0, 59), d.between(0, 59)).getTime() }
    const put = (type, page, more, seconds = 2) => { clock += seconds * 1000; out.get(day).push({ v: 1, type, visitor, app: plan.app, at: clock, page, ...more }) }

    const spot = (b) => [b[0] + Math.floor(d.near() * b[2]), b[1] + Math.floor(d.near() * b[3])]
    const click = (page, cell, target) => { put('click', page.id, { width, cell: cell.join(','), target }); truth.clicks += 1 }
    const press = (page, e) => { const cell = spot(views.get(page.id + width).boxes[e.id]); if (!e.only || e.only === variant[main?.id]) click(page, cell, e.id) } // 그 안에만 있는 단추는 그 안을 본 사람만 누른다

    function visit(page, came) {
      const view = views.get(page.id + width), depth = d.between(45, 75)
      seenPages.add(page.id)
      put('scroll', page.id, { width, depth, rows: view.rows, boxes: view.boxes, ...(came ? { from: came } : {}) })
      for (const e of running.filter((x) => x.page === page.id)) { exposed.add(e.id); put('exposure', page.id, { width, experiment: e.id, variant: variant[e.id] }, 0) }
      const still = page.elements.find((e) => !e.clickable), lead = page.elements.find((e) => e.clickable)
      if (width === 'desktop' && page.elements.length) {
        const cells = {}, on = {}
        for (let k = 0; k < 9; k++) {
          const e = still && d.chance(0.4) ? still : d.pick(page.elements), cell = spot(view.boxes[e.id]).join(','), n = d.between(2, 9)
          cells[cell] = (cells[cell] ?? 0) + n; on[e.id] = (on[e.id] ?? 0) + n; truth.moves += n
        }
        put('move', page.id, { width, cells, on }, 5)
      }
      // 눌러도 아무 일이 없는 것 가운데 첫째(그림이나 표)를 셋에 하나가 눌러 본다
      for (const e of page.elements) {
        if (!d.chance(e === still ? 0.31 : e === lead ? 0.45 : e.clickable ? 0.07 : 0.02)) continue
        for (let k = d.between(1, e.clickable ? 1 : 3); k > 0; k--) press(page, e)
      }
      if (extra.chance(0.08)) click(page, [-9 + Math.floor(extra.near() * 18), extra.between(1, 12)], 'other') // 이름을 적어 두지 않은 곳
      const deep = Math.min(100, depth + d.between(0, 60))
      if (deep > depth) put('scroll', page.id, { width, depth: deep }, 4)
    }
    const reach = (goal, page) => { did.add(goal); put('goal', page, { width, goal }, 20); if (d.chance(0.1)) put('goal', page, { width, goal }) } // 열에 하나는 두 번 마친다

    arrive(first)
    const channel = plan.channels.length && d.chance(0.75) ? plan.channels[Math.min(Math.floor(d.roll() * d.roll() * plan.channels.length * 1.6), plan.channels.length - 1)].id : null
    const came = channel && /blog$/.test(channel) ? `${channel}.3` : channel
    const last = path.at(-1), home = path[0]
    let reached
    if (main) { // 첫 화면에서 시험 화면까지 차례로 간다. 스무 명에 하나는 시험 화면으로 바로 온다
      const start = d.chance(0.05) ? path.length - 1 : 0
      if (!start && running.includes(main) && d.chance(0.002)) { odd.set(main.id, 'goalBeforeSeen'); reach(main.goal, home.id) }
      reached = true
      for (let k = start; k < path.length && reached; k++) { visit(path[k], k === start && came); reached = k === path.length - 1 || d.chance(0.58) }
    } else { // 차례가 없는 사이트 — 첫 화면이나 다른 화면 하나로 와서 한두 곳을 더 본다
      const start = d.chance(0.6) ? home : d.pick(plan.pages)
      visit(start, came)
      if (d.chance(0.5)) visit(d.pick(plan.pages))
      reached = true
    }
    if (reached) {
      const at = main ? last.id : [...seenPages].at(-1)
      if (!odd.size && d.chance(rate[main && running.includes(main) ? variant[main.id] : 'A'])) {
        const finish = main && last.elements.findLast((e) => e.clickable)
        if (finish) press(last, finish)
        reach(plan.primaryGoal, at)
      }
      const next = plan.pages[path.length]
      if (did.has(plan.primaryGoal) && main && next) visit(next)
      for (const g of plan.goals) if (g.id !== plan.primaryGoal && d.chance(did.has(plan.primaryGoal) && main ? 0.8 : main ? 0 : 0.1)) reach(g.id, [...seenPages].at(-1))
      if (main && exposed.has(main.id) && !odd.size && d.chance(0.002)) { // 번호를 지웠다 되살리는 것처럼 두 안을 다 본 사람
        odd.set(main.id, 'sawBoth'); put('exposure', main.page, { width, experiment: main.id, variant: variant[main.id] === 'A' ? 'B' : 'A' })
      }
    }
    if (main && path.length > 1 && seenPages.has(last.id) && seenPages.has(path.at(-2).id) && !did.has(main.goal) && extra.chance(0.18)) { // 마치지 않고 앞 화면으로 되돌아가 훑어본 사람
      for (const p of extra.chance(0.25) ? [path.at(-2), last] : [path.at(-2)]) { const { rows, boxes } = views.get(p.id + width); put('scroll', p.id, { width, depth: extra.between(40, 60), rows, boxes }, 15) }
    }
    if (first < days - 1 && d.chance(0.08)) { arrive(d.between(first + 1, days - 1)); visit(home) } // 다른 날 다시 온 사람

    truth.visitors += 1
    for (const p of seenPages) truth.pages[p] += 1
    for (const g of did) truth.goals[g] += 1
    for (const e of running) {
      if (!exposed.has(e.id)) continue
      const t = truth.experiments[e.id]
      if (odd.has(e.id)) { t[odd.get(e.id)] += 1; continue }
      t[variant[e.id]].seen += 1
      if (did.has(e.goal)) t[variant[e.id]].done += 1
    }
  }
  for (const rows of out.values()) rows.sort((a, b) => a.at - b.at)
  return { days: out, truth }
}
