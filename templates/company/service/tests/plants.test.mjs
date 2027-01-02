import assert from 'node:assert/strict'
import test from 'node:test'
import { readCsv, writeCsv } from '../src/plants.mjs'

const read = (text) => readCsv(new TextEncoder().encode(text))
const HEAD = 'name,every_days,last_watered\n'
// templates/company/contracts/examples/plants.csv 와 같은 내용
const EXAMPLE = HEAD + '창가 몬스테라,7,2026-12-29\n"허브, 책상 위",2,2026-12-31\n입구 산세베리아,21,\n'

test('약속의 예시를 읽고 그대로 다시 쓴다', () => {
  const { plants, problems } = read(EXAMPLE)
  assert.deepEqual(problems, [])
  assert.deepEqual(plants[1], { name: '허브, 책상 위', every: 2, last: '2026-12-31' })
  assert.equal(writeCsv(plants), EXAMPLE)
})

test('윈도의 줄바꿈, 마지막 줄바꿈 없음, 따옴표 속 따옴표를 읽는다', () => {
  const { plants } = read(HEAD.replace('\n', '\r\n') + '"키 큰 ""장군""",365,\r\n허브,1,2028-02-29')
  assert.deepEqual(plants.map((p) => p.name), ['키 큰 "장군"', '허브'])
  assert.deepEqual(read(writeCsv(plants)).plants, plants)
})

test('틀린 줄의 번호와 이유를 모두 알리고 하나도 읽지 않는다', () => {
  const { plants, problems } = read(HEAD + '허브,2,\n=1+1,2,\n허브2,0,\n허브3,3,2027-02-30\n"허브4,3,\n허브5,3\n')
  assert.deepEqual(plants, [])
  assert.deepEqual(problems.map((p) => p.split(':')[0]), ['3번째 행', '4번째 행', '5번째 행', '6번째 행', '7번째 행'])
})

test('이름의 규칙: 1~40자, 수식 글자로 시작하지 않음, 줄바꿈 없음', () => {
  const ok = (name) => read(`${HEAD}"${name}",1,\n`).problems.length === 0
  assert.ok(ok('가'.repeat(40)) && ok('🌵'.repeat(40)) && ok('a=b') && ok('a\tb'))
  for (const bad of ['', '  ', '가'.repeat(41), '+1', '-1', '@a', '=a', 'a\rb', 'a\nb']) assert.ok(!ok(bad), JSON.stringify(bad))
  for (const every of ['366', '-1', '1.5', '1e2', ' 7', '000', '0007', '']) assert.ok(read(`${HEAD}허브,${every},\n`).problems.length, every)
})

test('첫 줄이 다르거나, 200개가 넘거나, UTF-8 이 아니거나, 비어 있으면 읽지 않는다', () => {
  assert.match(read('이름,주기\n').problems[0], /첫 행/)
  assert.equal(read(HEAD + '허브,1,\n'.repeat(200)).plants.length, 200)
  assert.match(read(HEAD + '허브,1,\n'.repeat(201)).problems[0], /200개까지/)
  assert.match(readCsv(new Uint8Array([0xc7, 0xe3, 0xba, 0xea])).problems[0], /UTF-8/)
  assert.ok(read('').problems.length && read(HEAD).problems.length)
})

test('따옴표가 아주 많은 줄도 금방 물리친다', () => {
  const from = Date.now()
  read(HEAD + '"'.repeat(90_001) + '\n')
  assert.ok(Date.now() - from < 1000)
})
