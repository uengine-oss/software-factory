// 재는 목록(growth.plan.json)과 방문 기록 한 줄의 꼴 — 무엇을 받고 무엇을 버릴지는 모두 여기서 정한다.
// 꼴의 원본은 templates/company/contracts/schema/growth-event.schema.json 이고, 시험이 둘을 견준다.
import { readFileSync, statSync } from 'node:fs'

export const MAP_CELL = 40
const ID = /^[a-z][a-z0-9-]{0,39}$/, SPOT = /^-?\d{1,3},\d{1,3}$/, FROM = /^([a-z][a-z0-9-]{0,39})(?:\.(\d{1,6}))?$/
const VISITOR = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/

const like = (pattern) => (v) => typeof v === 'string' && pattern.test(v)
const whole = (low, high) => (v) => Number.isInteger(v) && v >= low && v <= high
const one = (...words) => (v) => words.includes(v)
// { 이름: 값 } — 이름과 값을 모두 본다. 한 줄에 너무 많이 담지 못하게 수도 본다
const each = (name, value, most) => (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
  && Object.keys(v).length <= most && Object.entries(v).every(([k, x]) => name(k) && value(x))

const id = like(ID), cell = like(SPOT), times = whole(1, 10000), width = one('desktop', 'phone')
const box = (v) => Array.isArray(v) && v.length === 4 && v.every(whole(-200, 500))
const ALWAYS = { v: one(1), type: () => true, visitor: like(VISITOR), app: one('service', 'site'), at: whole(0, Number.MAX_SAFE_INTEGER) }
// 종류마다 [꼭 있어야 하는 것, 있어도 되는 것]
const KINDS = new Map(Object.entries({
  scroll: [{ page: id, width, depth: whole(0, 100) }, { rows: whole(1, 500), boxes: each(id, box, 60), from: like(FROM) }],
  move: [{ page: id, width, cells: each(cell, times, 500), on: each(id, times, 60) }, {}],
  click: [{ page: id, width, cell, target: id }, {}],
  exposure: [{ page: id, experiment: id, variant: one('A', 'B') }, { width }],
  goal: [{ page: id, goal: id }, { width }],
  forget: [{}, {}],
}))

/** 한 줄의 꼴이 맞나. 약속에 없는 칸이 하나라도 있으면 틀린 것이다(글을 끼워 넣을 자리를 주지 않는다). */
export function wellFormed(row) {
  const kind = row !== null && typeof row === 'object' && KINDS.get(row.type)
  if (!kind) return false
  const must = { ...ALWAYS, ...kind[0] }, may = kind[1]
  return Object.keys(must).every((k) => Object.hasOwn(row, k))
    && Object.entries(row).every(([k, v]) => (Object.hasOwn(must, k) ? must[k](v) : Object.hasOwn(may, k) && may[k](v)))
}

/**
 * 이 줄에 든 이름이 모두 목록에 있나(온 곳은 따로 본다 — channelOf).
 * 단추는 어느 화면의 것이든 목록에 있으면 된다. 여러 화면에 함께 나오는 단추 때문에 본 기록을 통째로 잃지 않게. 보고서는 그 화면의 것만 센다.
 */
export function named(row, plan) {
  const has = (name) => plan.pages.some((p) => p.elements.some((e) => e.id === name))
  if (!plan.pages.some((p) => p.id === row.page)) return false
  if (row.type === 'click') return row.target === 'other' || has(row.target)
  if (row.type === 'move') return Object.keys(row.on).every(has)
  if (row.type === 'scroll') return Object.keys(row.boxes ?? {}).every(has)
  if (row.type === 'goal') return plan.goals.some((g) => g.id === row.goal)
  return plan.experiments.some((e) => e.id === row.experiment)
}

/** 'site-blog.3' → { id: 'site-blog', post: 3 }. 목록에 없으면 null — 「그 밖」으로 센다. */
export function channelOf(from, plan) {
  const [, name, post] = FROM.exec(from ?? '') ?? []
  return plan.channels.some((c) => c.id === name) ? { id: name, post: post === undefined ? null : Number(post) } : null
}

/** 어디까지 갔나를 볼 화면 — 대표 목표를 재는 시험의 화면까지. 그런 시험이 없으면 목록의 화면 모두. */
export function pathPages(plan) {
  const test = plan.experiments.find((e) => e.goal === plan.primaryGoal)
  return test ? plan.pages.slice(0, plan.pages.findIndex((p) => p.id === test.page) + 1) : plan.pages
}

export function readPlan(file, app) {
  const plan = JSON.parse(readFileSync(file, 'utf8'))
  if (plan.v !== 'growth-plan/1' || plan.app !== app) throw new Error(`${app} 의 재는 목록(growth-plan/1)이 아님`)
  return plan
}

/** 목록이 바뀌면 다시 읽는다. change 를 병합해 단추 이름이 늘어도 수집기를 다시 켜지 않게. */
export function livePlan(file, app) {
  const mark = () => { const s = statSync(file); return `${s.mtimeMs}:${s.size}` }
  let seen = mark(), plan = readPlan(file, app)
  return () => {
    try {
      const now = mark()
      if (now !== seen) { plan = readPlan(file, app); seen = now }
    } catch { /* 고치는 중이라 읽을 수 없으면 앞의 목록을 쓴다 */ }
    return plan
  }
}
