import test from 'node:test'
import assert from 'node:assert/strict'
import { judge, judgeBeforeAfter, needPerVariant, splitP } from '../stats.mjs'

const rule = { perVariant: 575, minDays: 7, days: 14 }
const group = (seen, done) => ({ seen, done })

test('필요한 사람 수는 시험 전에 정한 비율과 차이에서 나온다', () => {
  assert.equal(needPerVariant(0.2, 0.07), 575)
  assert.equal(needPerVariant(0.2, 0.1), 294)
  assert.equal(needPerVariant(0.1, 0.02), 3841)
  assert.throws(() => needPerVariant(0.2, 0))
  assert.throws(() => needPerVariant(0.95, 0.1))
})

test('정한 사람 수나 날수가 모자라면 아직 모름이고, 비율을 보이지 않는다', () => {
  const few = judge(group(3, 0), group(2, 2), { ...rule, days: 2 })
  assert.equal(few.verdict, 'unknown')
  assert.deepEqual(few.need, { perVariant: 573, days: 5 })
  assert.ok(!('bRate' in few.numbers) && !('diff' in few.numbers))
  assert.equal(judge(group(598, 122), group(606, 164), { ...rule, days: 6 }).verdict, 'unknown')
  assert.equal(judge(group(574, 100), group(575, 200), rule).verdict, 'unknown')
})

test('모두 채웠고 차이가 뚜렷하면 나은 쪽을 말한다', () => {
  const won = judge(group(598, 122), group(606, 164), rule)
  assert.equal(won.verdict, 'higher')
  assert.ok(won.numbers.low > 0 && won.numbers.high > won.numbers.diff)
  assert.equal(judge(group(606, 164), group(598, 122), rule).verdict, 'lower')
})

test('모두 채웠어도 차이가 작으면 차이를 확인하지 못함이다', () => {
  assert.equal(judge(group(620, 130), group(611, 134), rule).verdict, 'no-clear-difference')
  assert.equal(judge(group(600, 0), group(600, 0), rule).verdict, 'no-clear-difference')
})

test('나뉜 수가 반반에서 크게 벗어나면 읽지 않는다', () => {
  assert.equal(judge(group(900, 180), group(700, 210), rule).verdict, 'broken-split')
  assert.ok(splitP(598, 606) > 0.5)
  assert.ok(splitP(900, 700) < 0.001)
})

test('앞뒤를 견줄 때는 나뉜 수를 보지 않고, 앞이 적으면 뒤를 더 모은다', () => {
  const early = judgeBeforeAfter(group(612, 104), group(41, 9), { ...rule, days: 3 })
  assert.equal(early.verdict, 'unknown')
  assert.deepEqual(early.need, { perVariant: 502, days: 4 })
  assert.ok(!('bRate' in early.numbers))
  assert.equal(judgeBeforeAfter(group(598, 122), group(2000, 540), rule).verdict, 'higher')
  assert.deepEqual(judgeBeforeAfter(group(200, 40), group(5000, 1400), rule), { verdict: 'unknown', numbers: { aSeen: 200, aDone: 40, bSeen: 5000, bDone: 1400, perVariant: 575 }, need: null })
  assert.equal(judgeBeforeAfter(group(0, 0), group(600, 100), rule).need, null)
})
