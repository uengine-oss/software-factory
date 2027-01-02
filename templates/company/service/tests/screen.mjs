// 화면 시험(npm run test:screen). 이 컴퓨터의 Chrome 으로 실제 화면을 연다. Chrome 이 없으면 건너뛴다.
// SHOTS=<폴더> 를 주면 화면 사진을 남긴다.
import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import test, { after, before } from 'node:test'
import { CHROME, openChrome } from './chrome.mjs'
import { open } from './helper.mjs'

const skip = !CHROME && 'Chrome 을 찾지 못함(CHROME=<경로> 로 알려 주세요)'
const TO = 'http://127.0.0.1:9' // 아무도 듣지 않는 곳 — 수집기가 꺼진 것과 같다
/** 방문 기록 수집 도구의 대역. 불린 것을 적어 두고, 수집기에 보내 본다. */
const fake = (variant) => `const growth = { told: [], init() { return 'yes' }, forget() {},
  variant(name) { this.told.push(name); return '${variant}' },
  goal(name) { this.told.push(name); fetch('${TO}/collect', { method: 'POST', body: '[]' }).catch(() => {}) } }`

let chrome
before(async () => { if (!skip) chrome = await openChrome() })
after(() => chrome?.close())

const steps = '[...document.querySelectorAll("form[data-signup] fieldset")].map((f) => !f.hidden && getComputedStyle(f).visibility === "visible")'
const waitFor = async (tab, code) => { for (let i = 0; i < 60; i++) { if (await tab.run(code)) return; await new Promise((r) => setTimeout(r, 50)) } assert.fail('기다려도 오지 않음: ' + code) }

test('폭 390 · 1280 에서 옆으로 넘치지 않고, 막힌 것이나 오류가 없다', { skip }, async (t) => {
  const { visitor, home } = await open(t)
  // 가장 긴 이름과 열두 명으로 채운 모둠
  const me = visitor()
  await me.signup('가'.repeat(20), 'W'.repeat(20))
  const invite = await me.invite()
  for (let i = 1; i < 12; i++) await visitor().join(invite, i % 2 ? `다온 ${i}` : `아주아주 긴 별명을 쓰는 이 ${i}`)
  for (const [name, every, last] of [['창가 몬스테라', '2', '2027-01-04'], ['W'.repeat(40), '1', '2027-01-02'], ['책상 위 허브', '3', '2027-01-05'], ['가'.repeat(40), '7', '']]) await me.post('/plants', { name, every, last })
  await me.post('/rest', [['rest', '0'], ['rest', '5'], ['rest', '6']])
  const empty = visitor()
  await empty.signup('새 모둠')
  const wrong = []
  for (const width of [390, 1280]) {
    for (const [name, path, who] of [['home', '/'], ['signup', '/signup'], ['login', '/login'], ['import-guest', '/import'], ['join', '/join?invite=' + invite], ['not-found', '/none'], ['board', '/board', me], ['board-empty', '/board', empty], ['import', '/import', me]]) {
      const tab = await chrome.tab({ width })
      if (who) { // 로그인한 쿠키를 넣는다
        await tab.go(home + '/login')
        await tab.cookie(who.cookie, home)
      }
      await tab.go(home + path)
      await tab.run('document.querySelectorAll("details").forEach((d) => { d.open = true })')
      const wide = await tab.run(`innerWidth !== ${width} || document.documentElement.scrollWidth > ${width} ? [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > ${width}).map((e) => e.tagName + '.' + e.className) : []`)
      for (const what of [...wide, ...tab.problems]) wrong.push(`${name} ${width}: ${what}`)
      if (process.env.SHOTS) { mkdirSync(process.env.SHOTS, { recursive: true }); writeFileSync(join(process.env.SHOTS, `${name}-${width}.png`), await tab.shot()) }
    }
  }
  assert.deepEqual(wrong, [])
})

test('안 B: 모둠을 먼저 묻고, 엔터로 넘어가 가입을 마치면 목표를 한 번 알린다', { skip }, async (t) => {
  const { home } = await open(t, { growthTo: TO })
  const tab = await chrome.tab({ width: 390, scripts: { '/growth.js': fake('B') } })
  await tab.go(home + '/signup')
  assert.deepEqual(await tab.run(steps), [true, false])
  await tab.enter() // 비어 있으면 넘어가지 않는다
  await tab.type('[name=group]', '우리 집')
  await tab.enter()
  await waitFor(tab, 'document.activeElement.name === "nick"')
  assert.deepEqual(await tab.run(steps), [false, true])
  await tab.run('document.querySelector("[data-back]").click()')
  assert.deepEqual(await tab.run(steps), [true, false])
  await tab.run('document.querySelector("[data-growth=signup-next]").click()')
  await tab.type('[name=nick]', '가람')
  await tab.type('[name=password]', 'watering-can')
  await tab.load(() => tab.enter())
  assert.equal(await tab.run('location.pathname'), '/board')
  assert.deepEqual(await tab.run('growth.told'), ['signup-done'])
  await tab.go(home + '/board')
  assert.deepEqual(await tab.run('growth.told'), [])
  assert.deepEqual(tab.problems, [])
})

test('안 A, 스크립트가 막힘, 늦게 옴: 모두 한 화면으로 보이고 가입이 된다', { skip }, async (t) => {
  const { home } = await open(t, { growthTo: TO })
  for (const [what, scripts, delay, told] of [['안 A', { '/growth.js': fake('A') }, 0, 1], ['막힘', { '/growth.js': null }, 0], ['둘 다 막힘', { '/growth.js': null, '/app.js': null }, 0], ['늦음', { '/growth.js': fake('B') }, 1500, 0]]) {
    const tab = await chrome.tab({ width: 1280, scripts, delay })
    await tab.go(home + '/signup')
    await waitFor(tab, `${steps}.every(Boolean)`)
    if (told !== undefined) assert.equal(await tab.run('growth.told.length'), told, what) // 늦었으면 보았다고 세지 않는다
    await tab.type('[name=group]', what)
    await tab.type('[name=nick]', '가람')
    await tab.type('[name=password]', 'watering-can')
    await tab.load(() => tab.enter())
    assert.equal(await tab.run('document.querySelector("h1").textContent'), what)
  }
})
