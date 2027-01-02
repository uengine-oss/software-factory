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

  serve     --plan <app>=<파일>… --origin <app>=<주소>… [--port 4350]   수집기를 켠다
  report    --app <app> [--source real|practice] [--since 날짜] [--full]  결과를 읽는다(growth-report/1)
  screens   --app <app> --url <제품 주소>                                결과 화면의 바탕이 될 제품 화면을 읽는다
  practice  --app <app> [--people 2400] [--seed 7] [--days 14] [--from 날짜] [--a 비율] [--b 비율]
                                                                        연습용 기록을 만든다
  need      --baseline 0.20 --lift 0.07                                 한 안에 필요한 사람 수
  judge     --a 본,마친 --b 본,마친 --need 수 --days 수 [--min-days 7]     시험의 두 안
  judge     --before 본,마친 --after 본,마친 --need 수 --days 수           바꾸기 앞과 뒤
  wipe      --app <app> --source real|practice                          그 기록을 모두 지운다

  <app> 은 service 또는 site. 날짜는 2027-01-05 처럼 적는다.
  --state <폴더>  기록을 두는 곳(기본: 이 작업 공간의 .change-board)
  --plan <app>=<파일>  재는 목록(기본: company/<app>/growth.plan.json, 없으면 templates/company 의 원본)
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
  need(v !== undefined, `--${key} 가 필요해요`)
  need(Number.isFinite(v) && v >= low && v <= high && (!whole || Number.isInteger(v)), `--${key} 값이 맞지 않아요`)
  return v
}
const day = (o, key, fallback) => { const v = o[key] ?? fallback; need(v === undefined || (/^\d{4}-\d\d-\d\d$/.test(v) && shiftDay(v, 0) === v), `--${key} 는 2027-01-05 처럼 적어요`); return v }
const group = (o, key) => {
  const [seen, done, ...more] = (o[key] ?? '').split(',').map(Number)
  need(!more.length && Number.isInteger(seen) && Number.isInteger(done) && done >= 0 && seen >= done, `--${key} 는 「본 사람,마친 사람」으로 적어요. 예: 598,122`)
  return { seen, done }
}
const pairs = (all) => (all ?? []).map((text) => {
  const [app, value] = [text.slice(0, text.indexOf('=')), text.slice(text.indexOf('=') + 1)]
  need(['service', 'site'].includes(app) && value, '「service=…」이나 「site=…」로 적어요')
  return [app, value]
})

function planFile(o, app) {
  const given = pairs(o.plan).find(([a]) => a === app)?.[1]
  const found = given ? resolve(given) : ['company', 'templates/company'].map((d) => join(ROOT, d, app, 'growth.plan.json')).find(existsSync)
  need(found && existsSync(found), `${app} 의 growth.plan.json 을 찾지 못했어요`)
  return found
}
const open = (o, source) => openStore(stateOf(o), o.app, source)
const stateOf = (o) => resolve(o.state ?? join(ROOT, '.change-board'))
const appOf = (o) => { need(['service', 'site'].includes(o.app), '--app 은 service 또는 site 예요'); return o.app }
const sourceOf = (o, fallback) => { const s = o.source ?? fallback; need(['real', 'practice'].includes(s), '--source 는 real 또는 practice 예요'); return s }

const COMMANDS = {
  serve(o) {
    const plans = pairs(o.plan), origins = pairs(o.origin), port = number(o, 'port', 4350, { high: 65535, whole: true })
    need(plans.length, '--plan 이 하나는 있어야 해요')
    for (const [app, origin] of origins) {
      need(plans.some(([a]) => a === app), `--origin 에 적은 ${app} 의 --plan 이 없어요`)
      need(URL.canParse(origin) && new URL(origin).origin === origin, '--origin 은 http://127.0.0.1:4330 처럼 주소까지만 적어요')
    }
    const apps = Object.fromEntries(plans.map(([app]) => [app, { plan: livePlan(planFile(o, app), app), origins: origins.filter(([a]) => a === app).map(([, v]) => v) }]))
    for (const [app, { origins: mine }] of Object.entries(apps)) need(mine.length, `${app} 의 --origin 이 필요해요`)
    const server = createCollector({ state: stateOf(o), apps })
    server.on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${port} 번을 이미 쓰고 있어요. --port 로 다른 번호를 주세요` : `켜지 못했어요(${e.code})`); process.exit(1) })
    server.listen(port, '127.0.0.1', () => console.log(`반응 모으기: http://127.0.0.1:${server.address().port}`))
    for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => { server.close(() => process.exit(0)); server.closeAllConnections() })
  },

  report(o) {
    const app = appOf(o), source = sourceOf(o, 'real'), plan = readPlan(planFile(o, app), app), store = open(o, source), since = day(o, 'since')
    store.prune(plan.retentionDays) // 수집기를 오래 꺼 두었어도 기한이 지난 기록은 읽지 않고 지운다
    print(buildReport({ plan, source, entries: store.read(since), dropped: store.dropped(since), oldest: store.days()[0] ?? null, full: o.full }))
  },

  async screens(o) {
    const app = appOf(o), plan = readPlan(planFile(o, app), app)
    need(/^http:\/\/127\.0\.0\.1:\d+$/.test(o.url ?? ''), '--url 은 http://127.0.0.1:4330 처럼 이 컴퓨터의 주소만 적어요')
    print({ app, pages: await readScreens(plan, o.url) })
  },

  practice(o) {
    const app = appOf(o), plan = readPlan(planFile(o, app), app), store = open(o, 'practice')
    need(o.source === undefined || o.source === 'practice', '연습용 기록은 practice 에만 만들어요')
    const days = number(o, 'days', Math.min(14, plan.retentionDays), { low: 1, high: plan.retentionDays, whole: true }), from = day(o, 'from', shiftDay(dayOf(Date.now()), -days))
    need(from > shiftDay(dayOf(Date.now()), -plan.retentionDays), `--from 은 ${plan.retentionDays}일 안이어야 해요. 그보다 앞선 기록은 지워져요`)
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
    appOf(o); need(o.source, '무엇을 지울지 --source real 이나 --source practice 로 적어요')
    const source = sourceOf(o)
    print({ app: o.app, source, removedDays: open(o, source).wipe() })
  },
}

try {
  const [name, ...rest] = process.argv.slice(2)
  if (!name || name === 'help' || name === '--help') { console.log(HELP); process.exit(name ? 0 : 2) }
  need(Object.hasOwn(COMMANDS, name), `모르는 명령이에요: ${name}\n\n${HELP}`)
  let values
  try { ({ values } = parseArgs({ args: rest, options: OPTIONS })) } catch (e) { throw new Wrong(e.message) }
  await COMMANDS[name](values)
} catch (e) {
  if (!(e instanceof Wrong || e instanceof RangeError || e.code === 'ENOENT' || e instanceof SyntaxError || /growth-plan/.test(e.message))) throw e
  console.error(e.message)
  process.exit(2)
}
