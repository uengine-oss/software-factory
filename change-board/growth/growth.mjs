#!/usr/bin/env node
// 반응 모으기 도구의 명령. 바깥 패키지 없이 Node(20 이상)만으로 돈다. 쓰는 법은 아래 HELP 와 README.md.
import { existsSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { createCollector } from './collector.mjs'
import { livePlan, readPlan } from './plan.mjs'
import { makePractice } from './practice.mjs'
import { buildReport } from './report.mjs'
import { readScreens } from './screens.mjs'
import { judge, judgeBeforeAfter, needPerVariant } from './stats.mjs'
import { dayOf, openStore, shiftDay } from './store.mjs'

const ROOT = fileURLToPath(new URL('../..', import.meta.url))
const HELP = `쓰는 법: node change-board/growth/growth.mjs <명령>

  serve     --plan <app>=<파일>… --origin <app>=<주소>… [--port 4350]   방문 기록 수집기를 실행해요
  report    --app <app> [--source real|practice] [--since 날짜] [--full]  사용자 반응 분석 결과를 출력해요(growth-report/1)
  screens   --app <app> --url <제품 주소>                                히트맵 배경으로 쓸 제품 화면을 가져와요
  practice  --app <app> [--people 2400] [--seed 7] [--days 14] [--from 날짜] [--a 비율] [--b 비율]
                                                                        연습용 기록을 만들어요
  need      --baseline 0.20 --lift 0.07                                 화면마다 필요한 사람 수를 계산해요
  judge     --a 본,마친 --b 본,마친 --need 수 --days 수 [--min-days 7]     두 화면의 결과를 비교해 판단해요
  judge     --before 본,마친 --after 본,마친 --need 수 --days 수           개선 전과 개선 후의 결과를 비교해 판단해요
  wipe      --app <app> --source real|practice                          지정한 종류의 기록을 모두 지워요

  <app> 에는 service 또는 site를 써요. 날짜는 2027-01-05 처럼 적어요.
  --state <폴더>  기록을 저장할 폴더를 지정해요(기본: 이 작업 공간의 .change-board)
  --plan <app>=<파일>  수집할 항목과 비교할 시험을 정의한 파일을 지정해요(기본: company/<app>/growth.plan.json, 없으면 templates/company 의 원본)
`

class Wrong extends Error {} // 사람이 고칠 수 있는 틀림 — 이유만 보이고 끝낸다
const need = (ok, why) => { if (!ok) throw new Wrong(why) }
const print = (value) => console.log(JSON.stringify(value, null, 2))

const one = { type: 'string' }, many = { type: 'string', multiple: true }
const OPTIONS = {
  state: one, plan: many, origin: many, port: one, url: one, app: one, source: one, since: one, full: { type: 'boolean' },
  people: one, seed: one, days: one, from: one, a: one, b: one, baseline: one, lift: one, before: one, after: one, need: one, 'min-days': one,
}
const number = (o, key, fallback, { low = 0, high = Infinity, whole = false } = {}) => {
  const v = o[key] === undefined ? fallback : Number(o[key])
  need(v !== undefined, `--${key} 옵션을 지정해 주세요`)
  need(Number.isFinite(v) && v >= low && v <= high && (!whole || Number.isInteger(v)), `--${key} 값이 맞지 않아요`)
  return v
}
const day = (o, key, fallback) => { const v = o[key] ?? fallback; need(v === undefined || (/^\d{4}-\d\d-\d\d$/.test(v) && shiftDay(v, 0) === v), `--${key} 날짜는 2027-01-05 처럼 적어 주세요`); return v }
const group = (o, key) => {
  const [seen, done, ...more] = (o[key] ?? '').split(',').map(Number)
  need(!more.length && Number.isInteger(seen) && Number.isInteger(done) && done >= 0 && seen >= done, `--${key} 값은 「화면을 본 사람 수,목표 행동을 마친 사람 수」 순서로 적어 주세요. 예: 598,122`)
  return { seen, done }
}
const pairs = (all) => (all ?? []).map((text) => {
  const [app, value] = [text.slice(0, text.indexOf('=')), text.slice(text.indexOf('=') + 1)]
  need(['service', 'site'].includes(app) && value, '제품 이름과 값을 「service=…」 또는 「site=…」 형식으로 적어 주세요')
  return [app, value]
})

function planFile(o, app) {
  const given = pairs(o.plan).find(([a]) => a === app)?.[1]
  const found = given ? resolve(given) : ['company', 'templates/company'].map((d) => join(ROOT, d, app, 'growth.plan.json')).find(existsSync)
  need(found && existsSync(found), `${app} 제품의 growth.plan.json 파일을 찾지 못했어요`)
  return found
}
const open = (o, source) => openStore(stateOf(o), o.app, source)
const stateOf = (o) => resolve(o.state ?? join(ROOT, '.change-board'))
const appOf = (o) => { need(['service', 'site'].includes(o.app), '--app 값은 service 또는 site로 지정해 주세요'); return o.app }
const sourceOf = (o, fallback) => { const s = o.source ?? fallback; need(['real', 'practice'].includes(s), '--source 값은 real(실제 기록) 또는 practice(연습용 기록)로 지정해 주세요'); return s }

const COMMANDS = {
  serve(o) {
    const plans = pairs(o.plan), origins = pairs(o.origin), port = number(o, 'port', 4350, { high: 65535, whole: true })
    need(plans.length, '--plan 을 하나 이상 지정해 주세요')
    for (const [app, origin] of origins) {
      need(plans.some(([a]) => a === app), `--origin 에 지정한 ${app} 제품의 --plan 이 없어요`)
      need(URL.canParse(origin) && new URL(origin).origin === origin, '--origin 에는 http://127.0.0.1:4330 처럼 포트까지만 적어 주세요. 그 뒤의 경로는 넣지 않아요')
    }
    const apps = Object.fromEntries(plans.map(([app]) => [app, { plan: livePlan(planFile(o, app), app), origins: origins.filter(([a]) => a === app).map(([, v]) => v) }]))
    for (const [app, { origins: mine }] of Object.entries(apps)) need(mine.length, `${app} 제품의 --origin 을 지정해 주세요`)
    const server = createCollector({ state: stateOf(o), apps })
    server.on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${port} 포트를 이미 사용 중이에요. --port 로 다른 포트를 지정해 주세요` : `방문 기록 수집기를 실행하지 못했어요(${e.code})`); process.exit(1) })
    server.listen(port, '127.0.0.1', () => console.log(`방문 기록 수집기를 실행했어요: http://127.0.0.1:${server.address().port}`))
    for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => { server.close(() => process.exit(0)); server.closeAllConnections() })
  },

  report(o) {
    const app = appOf(o), source = sourceOf(o, 'real'), plan = readPlan(planFile(o, app), app), store = open(o, source), since = day(o, 'since')
    store.prune(plan.retentionDays) // 수집기를 오래 꺼 두었어도 기한이 지난 기록은 읽지 않고 지운다
    print(buildReport({ plan, source, entries: store.read(since), dropped: store.dropped(since), oldest: store.days()[0] ?? null, full: o.full }))
  },

  async screens(o) {
    const app = appOf(o), plan = readPlan(planFile(o, app), app)
    need(/^http:\/\/127\.0\.0\.1:\d+$/.test(o.url ?? ''), '--url 에는 http://127.0.0.1:4330 처럼 이 컴퓨터에서 실행 중인 제품의 주소를 적어 주세요')
    print({ app, pages: await readScreens(plan, o.url) })
  },

  practice(o) {
    const app = appOf(o), plan = readPlan(planFile(o, app), app), store = open(o, 'practice')
    need(o.source === undefined || o.source === 'practice', '연습용 기록을 만들 때 --source 값은 practice 여야 해요')
    const days = number(o, 'days', Math.min(14, plan.retentionDays), { low: 1, high: plan.retentionDays, whole: true }), from = day(o, 'from', shiftDay(dayOf(Date.now()), -days))
    need(from > shiftDay(dayOf(Date.now()), -plan.retentionDays), `--from 에는 최근 ${plan.retentionDays}일 안의 날짜를 적어 주세요. 그보다 앞선 기록은 지워져요`)
    const people = number(o, 'people', 2400, { low: 1, high: 20000, whole: true }), seed = number(o, 'seed', 7, { whole: true, high: 2 ** 31 })
    const share = { high: 1 }, rates = { a: o.a && number(o, 'a', 0, share), b: o.b && number(o, 'b', 0, share) }
    const made = makePractice({ plan, people, seed, from, days, rates: Object.fromEntries(Object.entries(rates).filter(([, v]) => v !== undefined)) })
    for (const [date, rows] of made.days) store.write(date, rows) // 그날의 앞선 연습용 기록은 바뀐다
    print({ source: 'practice', app, from, to: shiftDay(from, days - 1), seed, truth: made.truth })
  },

  need(o) { print({ perVariant: needPerVariant(number(o, 'baseline'), number(o, 'lift')) }) },

  judge(o) {
    const rule = { perVariant: number(o, 'need', undefined, { low: 1, whole: true }), minDays: number(o, 'min-days', 7), days: number(o, 'days') }
    print(o.before || o.after ? judgeBeforeAfter(group(o, 'before'), group(o, 'after'), rule) : judge(group(o, 'a'), group(o, 'b'), rule))
  },

  wipe(o) {
    appOf(o); need(o.source, '삭제할 기록의 종류를 --source real 또는 --source practice 로 지정해 주세요')
    const source = sourceOf(o)
    print({ app: o.app, source, removedDays: open(o, source).wipe() })
  },
}

try {
  const [name, ...rest] = process.argv.slice(2)
  if (!name || name === 'help' || name === '--help') { console.log(HELP); process.exit(name ? 0 : 2) }
  need(Object.hasOwn(COMMANDS, name), `지원하지 않는 명령이에요: ${name}\n\n${HELP}`)
  let values
  try { ({ values } = parseArgs({ args: rest, options: OPTIONS })) } catch (e) { throw new Wrong(e.message) }
  await COMMANDS[name](values)
} catch (e) {
  if (!(e instanceof Wrong || e instanceof RangeError || e.code === 'ENOENT' || e instanceof SyntaxError || /growth-plan/.test(e.message))) throw e
  console.error(e.message)
  process.exit(2)
}
