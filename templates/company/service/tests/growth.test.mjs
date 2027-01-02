// 방문 기록 수집과 만나는 곳. 모으는 도구는 이 저장소의 것이 아니므로 부르는 약속만 본다.
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import test from 'node:test'
import { runInNewContext } from 'node:vm'
import { open } from './helper.mjs'

const at = (path) => new URL('../' + path, import.meta.url)
const PLAN = JSON.parse(readFileSync(at('growth.plan.json'), 'utf8'))
const TO = 'http://127.0.0.1:4350'

test('화면의 data-growth 이름이 모두 목록에 있고, 목록의 이름이 모두 그 화면에 있다', () => {
  for (const file of readdirSync(at('views/'))) {
    const used = [...readFileSync(at('views/' + file), 'utf8').matchAll(/data-growth="([^"]*)"/g)].map((m) => m[1])
    const listed = PLAN.pages.find((p) => p.id === file.replace('.html', ''))?.elements.map((e) => e.id) ?? []
    assert.deepEqual(used.sort(), listed.sort(), file)
  }
  for (const file of readdirSync(at('src/'))) assert.doesNotMatch(readFileSync(at('src/' + file), 'utf8'), /data-growth=/, file)
})

test('화면이 부르는 목표와 시험이 목록에 있다', () => {
  const routes = readFileSync(at('src/routes.mjs'), 'utf8')
  for (const { id } of PLAN.goals) assert.ok(routes.includes(`'${id}'`), id)
  const [, variant] = readFileSync(at('public/app.js'), 'utf8').match(/ask\('variant', '([^']+)'\)/)
  assert.equal(PLAN.experiments.find((e) => e.page === 'signup').id, variant)
})

test('모으는 곳이 없으면 스크립트를 부르지도 않는다', async (t) => {
  const me = (await open(t)).visitor()
  const home = await me.get('/')
  assert.doesNotMatch(home.text, /growth\.js|name="growth"/)
  assert.match(home.headers['content-security-policy'], /connect-src 'self';/)
})

test('모으는 곳이 있으면 재는 화면에서만 부르고, 보안 머리말에는 그 주소만 더한다', async (t) => {
  const me = (await open(t, { growthTo: TO })).visitor()
  const signup = await me.get('/signup')
  assert.match(signup.text, /data-app="service" data-to="http:\/\/127\.0\.0\.1:4350" data-page="signup" data-experiments="signup-steps"/)
  assert.ok(signup.headers['content-security-policy'].includes(`connect-src 'self' ${TO};`))
  for (const path of ['/login', '/import', '/없음']) assert.doesNotMatch((await me.get(encodeURI(path))).text, /growth\.js/, path)
  const odd = (await open(t, { growthTo: "http://a; script-src *" })).visitor()
  assert.match((await odd.get('/')).headers['content-security-policy'], /connect-src 'self';/)
})

test('가입과 첫 화분은 실제로 된 뒤에 한 번만 알린다', async (t) => {
  const me = (await open(t, { growthTo: TO })).visitor()
  const goals = async () => (await me.board()).match(/data-goals="([^"]*)"/)[1]
  await me.signup('우리 집', '가람', '짧음')
  await me.signup('우리 집')
  assert.deepEqual([await goals(), await goals()], ['signup-done', ''])
  const add = (name) => me.post('/plants', { name, every: '1', last: '' })
  await add('=틀림')
  assert.equal(await goals(), '')
  await add('허브')
  assert.equal(await goals(), 'first-plant')
  await add('고무나무')
  assert.equal(await goals(), '')
})

/** app.js 를 작은 대역 화면에서 돌린다. growth 는 도구의 대역이다. */
function runApp({ growth, visible = false, goals = '' }) {
  const button = () => ({ hidden: true, type: 'button', addEventListener() {} })
  const field = (parts) => ({ hidden: false, disabled: false, querySelector: (q) => parts[q] ??= { focus() {}, ...button() } })
  const fields = [field({}), field({})]
  const form = { dataset: { signup: '1' }, classList: { add(c) { form.ready = c } }, querySelectorAll: () => fields, addEventListener() {} }
  runInNewContext(readFileSync(at('public/app.js'), 'utf8'), {
    document: { body: { dataset: { goals } }, querySelector: () => form, querySelectorAll: () => [] },
    getComputedStyle: () => ({ visibility: visible ? 'visible' : 'hidden' }),
    ...(growth && { growth }),
  })
  return { ready: form.ready, variant: fields[1].hidden ? 'B' : 'A' }
}

test('안이 정해진 대로 그리고, 없거나 고장 났거나 늦으면 A 를 보인다', () => {
  const B = { init() {}, variant: () => 'B', goal() {} }
  const broken = () => { throw new Error('고장') }
  assert.deepEqual(runApp({ growth: B }), { ready: 'ready', variant: 'B' })
  assert.equal(runApp({ growth: { ...B, variant: () => 'A' } }).variant, 'A')
  assert.deepEqual(runApp({}), { ready: 'ready', variant: 'A' })
  assert.deepEqual(runApp({ growth: { init: broken, variant: broken, goal: broken }, goals: 'signup-done' }), { ready: 'ready', variant: 'A' })
  let asked = 0
  assert.equal(runApp({ growth: { ...B, variant: () => { asked += 1; return 'B' } }, visible: true }).variant, 'A')
  assert.equal(asked, 0) // 늦었으면 보았다고 세지도 않는다
})

test('마친 목표를 도구에 그대로 알린다', () => {
  const told = []
  runApp({ growth: { init() {}, variant: () => 'A', goal: (g) => told.push(g) }, goals: 'signup-done first-plant' })
  assert.deepEqual(told, ['signup-done', 'first-plant'])
})
