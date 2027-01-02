import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { openStore } from '../src/store.mjs'

function place(t) {
  const dir = mkdtempSync(join(tmpdir(), 'muldang-store-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  return join(dir, 'data', 'muldang.json')
}
const group = (name) => ({ id: name, name, invite: 'i-' + name, members: [], plants: [] })

test('저장한 것을 다시 켜서 읽는다. 파일은 나만 읽을 수 있다', (t) => {
  const file = place(t)
  const store = openStore(file)
  assert.equal(store.addGroup(group('우리 집')), true)
  assert.equal(store.addGroup(group('우리 집')), false)
  assert.equal(openStore(file).groupByInvite('i-우리 집').name, '우리 집')
  if (process.platform !== 'win32') assert.equal(statSync(file).mode & 0o777, 0o600)
})

test('꺼내 준 것을 고쳐도 저장된 것은 그대로다', (t) => {
  const store = openStore(place(t))
  store.addGroup(group('가'))
  store.groupByName('가').name = '나'
  assert.equal(store.groupByName('가').name, '가')
})

test('고치다가 실패하면 파일도 메모리도 앞의 것 그대로다', (t) => {
  const file = place(t)
  const store = openStore(file)
  store.addGroup(group('가'))
  const before = readFileSync(file, 'utf8')
  assert.throws(() => store.editGroup('가', (g) => { g.name = '나'; throw new Error('도중에 멈춤') }))
  mkdirSync(file + '.new') // 새 파일을 쓸 수 없는 상황
  assert.throws(() => store.editGroup('가', (g) => { g.name = '나' }))
  assert.equal(store.groupByName('가').name, '가')
  assert.equal(readFileSync(file, 'utf8'), before)
})

test('깨진 파일은 빈 것으로 덮지 않고 켜지 않는다', (t) => {
  const file = place(t)
  mkdirSync(join(file, '..'))
  writeFileSync(file, '{"v":1,')
  assert.throws(() => openStore(file))
  assert.equal(readFileSync(file, 'utf8'), '{"v":1,')
})

test('기한이 지난 로그인은 열리지 않고, 다음 로그인 때 지워진다', (t) => {
  const file = place(t)
  const store = openStore(file)
  store.addSession('옛것', { until: 10 }, 0)
  assert.ok(store.session('옛것', 9) && !store.session('옛것', 10))
  store.addSession('새것', { until: 99 }, 20)
  assert.deepEqual(Object.keys(JSON.parse(readFileSync(file, 'utf8')).sessions), ['새것'])
})
