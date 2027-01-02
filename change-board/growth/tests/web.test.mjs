// growth.js 가 안을 나누는 셈 — 브라우저 없이 흉내 낸 창에서. 동의 · 보내기 · 지우기는 진짜 브라우저로 본다(browser.mjs).
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { Script, createContext } from 'node:vm'
import { GROWTH } from './helpers.mjs'

const script = new Script(readFileSync(join(GROWTH, 'web/growth.js'), 'utf8'))
function visitor(id, tests) {
  const kept = { 'growth-consent': 'yes', 'growth-visitor': id }, nothing = () => {}
  const window = {
    document: { querySelector: (q) => (q.startsWith('meta') ? { dataset: { app: 'service', to: 'http://127.0.0.1:1', page: 'signup', experiments: tests.join(' ') } } : null), querySelectorAll: () => [], addEventListener: nothing, documentElement: {}, readyState: 'loading' },
    localStorage: { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v }, removeItem: (k) => { delete kept[k] } },
    navigator: {}, location: { pathname: '/signup', search: '' }, crypto: { randomUUID }, addEventListener: nothing, setInterval: nothing, clearInterval: nothing, setTimeout: nothing, innerWidth: 1280, AbortController,
  }
  window.window = window
  script.runInContext(createContext(window))
  return window.growth
}

test('반반으로 나뉘고, 시험끼리 얽히지 않고, 다시 와도 같다', () => {
  const N = 4000, cells = { AA: 0, AB: 0, BA: 0, BB: 0 }
  for (let i = 0; i < N; i++) {
    // 씨앗 대신 번호를 세어 늘 같은 결과가 나오게 한다
    const id = `${(i * 2654435761 >>> 0).toString(16).padStart(8, '0')}-0000-4000-8000-${String(i).padStart(12, '0')}`
    const g = visitor(id, ['signup-steps', 'home-words']), pair = g.variant('signup-steps') + g.variant('home-words')
    cells[pair] += 1
    if (i < 50) assert.equal(visitor(id, ['home-words', 'signup-steps']).variant('signup-steps'), pair[0])
  }
  const chi = Object.values(cells).reduce((sum, n) => sum + (n - N / 4) ** 2 / (N / 4), 0)
  assert.ok(chi < 16.3, `네 칸이 고르지 않음 ${JSON.stringify(cells)}`) // 자유도 3 · 천에 한 번
})

test('돌고 있지 않은 시험은 늘 A 다', () => {
  for (let i = 0; i < 30; i++) assert.equal(visitor(randomUUID(), ['signup-steps']).variant('other-test'), 'A')
})
