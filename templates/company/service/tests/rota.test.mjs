import assert from 'node:assert/strict'
import test from 'node:test'
import { addDays, dueDay, dueToday, isDay, localDay, onDuty, water, weekBoard, weekday } from '../src/rota.mjs'

const WED = '2027-01-06'
const people = (...rests) => rests.map((rest, i) => ({ name: ['가람', '나래', '다온'][i], rest }))
const plant = (more) => ({ id: 'p', name: '허브', every: 2, last: '', turn: 0, log: [], ...more })

test('날짜를 센다: 달 · 해 · 윤년을 넘고, 없는 날은 날짜가 아니다', () => {
  assert.equal(addDays('2026-12-30', 3), '2027-01-02')
  assert.equal(addDays('2028-02-28', 1), '2028-02-29')
  assert.equal(weekday(WED), 2)
  assert.ok(isDay('0001-01-01') && addDays('9999-12-31', 365) === '9999-12-31')
  assert.equal(localDay(new Date(2027, 0, 6, 23, 59)), WED)
  for (const bad of ['2027-02-29', '2027-13-01', '2027-1-6', '', 'x']) assert.equal(isDay(bad), false, bad)
})

test('물 줄 날은 마지막 날에서 며칠 뒤이고, 준 적이 없으면 오늘이다', () => {
  assert.equal(dueDay(plant({ last: '2027-01-05' }), WED), '2027-01-07')
  assert.equal(dueDay(plant(), WED), WED)
})

test('쉬는 요일이면 다음 사람이 맡고, 모두 쉬면 아무도 맡지 않는다', () => {
  assert.equal(onDuty(people([], []), 0, WED), 0)
  assert.equal(onDuty(people([2], []), 0, WED), 1)
  assert.equal(onDuty(people([2], [2], []), 1, WED), 2)
  assert.equal(onDuty(people([2], [2]), 0, WED), -1)
})

test('「물 줬어요」를 누르면 다음 날과 다음 당번이 정해진다. 다른 사람이 눌러도 차례는 한 번 넘어간다', () => {
  const group = { members: people([], [], []), plants: [plant()] }
  assert.equal(water(group, { plantId: 'p', seen: '', by: 2, today: WED }).done, true)
  assert.deepEqual(group.plants[0], plant({ last: WED, turn: 1, log: [{ day: WED, by: 2 }] }))
})

test('둘이 함께 눌러도 한 번만 적힌다. 자정을 넘겨 같은 화면에서 눌러도 같다', () => {
  const group = { members: people([], []), plants: [plant({ every: 1 })] }
  const press = (by, today) => water(group, { plantId: 'p', seen: '', by, today }).done
  assert.deepEqual([press(0, WED), press(1, WED), press(1, '2027-01-07')], [true, false, false])
  assert.equal(group.plants[0].turn, 1)
  assert.equal(group.plants[0].last, WED)
})

test('아직 물 줄 날이 아니면 적지 않는다', () => {
  const group = { members: people([]), plants: [plant({ last: '2027-01-05' })] }
  assert.equal(water(group, { plantId: 'p', seen: '2027-01-05', by: 0, today: WED }).done, false)
})

test('이번 주 표: 준 것 · 오늘 · 앞으로를 차례대로, 쉬는 날은 건너뛰어 그린다', () => {
  const group = { members: people([], [4], []), plants: [plant({ last: '2027-01-04', turn: 0, log: [{ day: '2027-01-04', by: 2 }, { day: '2027-01-01', by: 1 }] })] }
  const { plants: [row], today } = weekBoard(group, WED)
  assert.equal(today, 2)
  assert.deepEqual(row.turns, { 0: ['다온', 'done'], 2: ['가람', 'today'], 4: ['다온', 'next'], 6: ['가람', 'next'] })
})

test('오늘 할 일은 많이 밀린 것부터', () => {
  const group = { members: people([]), plants: [plant({ name: '오늘', last: '2027-01-04' }), plant({ name: '밀림', last: '2026-12-31' }), plant({ name: '내일', last: '2027-01-05' })] }
  assert.deepEqual(dueToday(group, WED).map((d) => [d.plant.name, d.late]), [['밀림', 4], ['오늘', 0]])
})
