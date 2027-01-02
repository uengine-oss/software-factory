// 결과 화면의 그림에 쓸 수 — 단계마다 남은 사람, 오간 길, 실제 화면 위에 겹칠 누른 자리.
//
// 이미 모은 기록만 다시 센다. 합친 수만 내고 한 사람의 길이나 번호는 내지 않는다.
// report.mjs 가 --full 일 때만 부른다. 개선안의 근거로 쓸 수 있는 것은 보고서의 findings 뿐이다.
import { channelOf, pathPages, wellFormed } from './plan.mjs'

const BREAK = 30 * 60 * 1000 // 이만큼 아무 기록이 없으면 다음 것은 새 방문이다
const LONGEST = 3 // 길은 세 걸음까지만. 그 뒤는 more 로 묶는다
const ROUTES = 5

const into = (map, key, fresh) => { if (!map.has(key)) map.set(key, fresh()); return map.get(key) }
const plus = (map, key, n = 1) => map.set(key, (map.get(key) ?? 0) + n)
const most = (map) => [...map].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))
const known = (plan, { row }) => wellFormed(row) && row.type !== 'forget' && plan.pages.find((p) => p.id === row.page)

/** 가입까지의 단계 — 앞 단계를 모두 지난 사람만 남긴다. people: 화면마다, done: 목표마다의 방문자 묶음 */
export function pathOf(plan, people, done) {
  const tested = plan.experiments.some((e) => e.goal === plan.primaryGoal), first = plan.goals.findIndex((g) => g.id === plan.primaryGoal)
  const pages = (tested ? pathPages(plan) : plan.pages.slice(0, 1)).map((p) => ({ step: 'page', id: p.id, label: p.label, who: people.get(p.id) }))
  const goals = plan.goals.slice(first, tested ? undefined : first + 1).map((g) => ({ step: 'goal', id: g.id, label: g.label, who: done.get(g.id) }))
  let left = null
  return [...pages, ...goals].slice(0, 10).map(({ who, ...step }) => {
    left = new Set(left ? [...left].filter((id) => who.has(id)) : who)
    return { ...step, visitors: left.size }
  })
}

/** 들어온 곳 → 본 화면의 차례 → 대표 목표를 마치거나(거기서 끝) 나감. 한 사람이 여러 번 왔으면 방문마다 센다. */
export function journeyOf(plan, entries) {
  const now = new Map(), visits = []
  for (const entry of entries) {
    if (!known(plan, entry)) continue
    const { row } = entry
    let visit = now.get(row.visitor)
    if (!visit || row.at - visit.last > BREAK) { visit = { from: 'other', steps: [], won: false }; now.set(row.visitor, visit); visits.push(visit) }
    visit.last = row.at
    if (visit.won) continue
    if (row.type === 'scroll' && row.rows) { // 화면을 열 때마다 한 번 오는 줄
      if (!visit.steps.length) visit.from = channelOf(row.from, plan)?.id ?? 'other'
      if (visit.steps.at(-1) !== `page:${row.page}`) visit.steps.push(`page:${row.page}`)
    }
    if (row.type === 'goal' && row.goal === plan.primaryGoal && visit.steps.length) { visit.won = true; visit.steps.push(`goal:${row.goal}`) }
  }
  const edges = new Map(), routes = new Map(), seen = visits.filter((v) => v.steps.length)
  for (const { from, steps, won } of seen) {
    const way = [`from:${from}`, ...steps.slice(0, LONGEST), ...(steps.length > LONGEST ? ['more'] : won ? [] : ['left'])]
    for (let i = 1; i < way.length; i++) plus(edges, JSON.stringify([i - 1, way[i - 1], way[i]]))
    plus(routes, JSON.stringify(way.slice(1)))
  }
  return {
    visits: seen.length,
    edges: most(edges).map(([key, n]) => { const [at, from, to] = JSON.parse(key); return { at, from, to, visits: n } }),
    routes: most(routes).slice(0, ROUTES).map(([key, n]) => ({ steps: JSON.parse(key), visits: n })),
  }
}

/**
 * 누른 자리를 「누른 것 안의 어디인지」로 바꾼다 — 창 너비가 달라도 지금 화면의 그것 위에 정확히 겹친다.
 * 시험이 진행 중인 화면은 새 화면(B)을 본 사람을 빼고 기존 화면(A)의 것만 센다. 끝낸 시험은 어느 쪽이 지금 화면인지 알 수 없으므로 나누지 않는다.
 * → Map('home desktop' → { visitors, reached, places: [{ on, visitors, clicks, at: [[가로 %, 세로 %, 번]] }] })
 *   이름 없는 곳(on: 'other')의 at 은 지도와 같은 [가로 칸, 세로 칸, 번]
 */
export function spotsOf(plan, entries) {
  const running = new Set(plan.experiments.filter((e) => e.state === 'running').map((e) => e.id))
  const sawB = new Set(entries.filter((e) => known(plan, e) && e.row.type === 'exposure' && e.row.variant === 'B' && running.has(e.row.experiment)).map(({ row }) => `${row.page} ${row.visitor}`))
  const maps = new Map(), boxes = new Map()
  for (const entry of entries) {
    const page = known(plan, entry), { row } = entry
    if (!page || !['scroll', 'move', 'click'].includes(row.type) || sawB.has(`${row.page} ${row.visitor}`)) continue
    const map = into(maps, `${row.page} ${row.width}`, () => ({ depth: new Map(), places: new Map() })), mine = `${row.page} ${row.width} ${row.visitor}`
    map.depth.set(row.visitor, Math.max(map.depth.get(row.visitor) ?? 1, row.depth ?? 1))
    if (row.boxes) boxes.set(mine, row.boxes)
    if (row.type !== 'click') continue
    const on = page.elements.some((e) => e.id === row.target) ? row.target : 'other', box = boxes.get(mine)?.[on], [x, y] = row.cell.split(',').map(Number)
    const inside = (cell, start, size) => Math.round(Math.min(1, Math.max(0, (cell + .5 - start) / size)) * 100)
    const at = on === 'other' ? [x, y] : box ? [inside(x, box[0], box[2]), inside(y, box[1], box[3])] : [50, 50]
    const place = into(map.places, on, () => ({ people: new Set(), at: new Map() }))
    place.people.add(row.visitor)
    plus(place.at, at.join())
  }
  return new Map([...maps].map(([key, { depth, places }]) => [key, {
    visitors: depth.size,
    reached: Array.from({ length: 10 }, (_, i) => [...depth.values()].filter((d) => d > i * 10).length),
    places: [...places].map(([on, { people, at }]) => ({ on, visitors: people.size, clicks: [...at.values()].reduce((a, b) => a + b, 0), at: most(at).slice(0, 5000).map(([spot, n]) => [...spot.split(',').map(Number), n]) }))
      .sort((a, b) => b.visitors - a.visitors || (a.on < b.on ? -1 : 1)),
  }]))
}
