// 차례 셈 — 언제 물을 주고 누가 당번인지. 자료를 받아 답만 내므로 시험하기 쉽다.
// 날짜는 모두 'YYYY-MM-DD' 글자다. 시각과 시간대가 끼어들지 않는다.
export const WEEK = ['월', '화', '수', '목', '금', '토', '일']
const DAY = 24 * 60 * 60 * 1000
const time = (day) => Date.parse(day + 'T00:00:00Z')
const LAST = time('9999-12-31') // 네 자리 해까지만 센다. 넘으면 글자로 앞뒤를 견줄 수 없다

export const addDays = (day, n) => new Date(Math.min(time(day) + n * DAY, LAST)).toISOString().slice(0, 10)
export const daysBetween = (from, to) => Math.round((time(to) - time(from)) / DAY)
export const weekday = (day) => (new Date(time(day)).getUTCDay() + 6) % 7 // 월요일이 0
export const isDay = (v) => /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(time(v)) && addDays(v, 0) === v

/** 이 컴퓨터의 시계로 오늘 */
export function localDay(now = new Date()) {
  const two = (n) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`
}

/** 물 줄 날. 한 번도 준 적이 없으면 오늘이다. */
export const dueDay = (plant, today) => (plant.last ? addDays(plant.last, plant.every) : today)

/** 그날의 당번(members 의 자리 번호). 쉬는 요일이면 다음 사람으로 넘어간다. 모두 쉬면 -1. */
export function onDuty(members, turn, day) {
  for (let i = 0; i < members.length; i++) {
    const who = (turn + i) % members.length
    if (!members[who].rest.includes(weekday(day))) return who
  }
  return -1
}
const nextTurn = (members, turn, who) => (who < 0 ? turn : (who + 1) % members.length)

/**
 * 「물 줬어요」. 누가 눌러도 차례는 당번을 기준으로 한 번 넘어간다.
 * seen 은 누른 사람의 화면에 있던 「마지막으로 물 준 날」이다. 그사이 달라졌으면 다른 사람이 먼저 누른 것이라 아무것도 바꾸지 않는다.
 */
export function water(group, { plantId, seen, by, today }) {
  const plant = group.plants.find((p) => p.id === plantId)
  if (!plant) return { done: false }
  if (plant.last !== seen || dueDay(plant, today) > today) return { done: false, plant }
  plant.turn = nextTurn(group.members, plant.turn, onDuty(group.members, plant.turn, today))
  plant.last = today
  plant.log = [...plant.log, { day: today, by }].slice(-7) // 이번 주 표에 그릴 만큼만 남긴다
  return { done: true, plant }
}

/** 이번 주 당번표. turns 는 {요일 번호: [별명, 'done' | 'today' | 'next']} */
export function weekBoard({ members, plants }, today) {
  const monday = addDays(today, -weekday(today))
  const sunday = addDays(monday, 6)
  const rows = plants.map((plant) => {
    const turns = {}
    const due = dueDay(plant, today)
    let turn = plant.turn
    for (let day = due < today ? today : due; day <= sunday; day = addDays(day, plant.every)) {
      const who = onDuty(members, turn, day)
      turns[weekday(day)] = [who < 0 ? '모두 쉼' : members[who].name, day === today ? 'today' : 'next']
      turn = nextTurn(members, turn, who)
    }
    for (const { day, by } of plant.log) if (day >= monday && day <= today) turns[weekday(day)] = [members[by].name, 'done']
    return { name: plant.name, turns }
  })
  return { days: WEEK, today: weekday(today), people: members.map((m) => m.name), plants: rows }
}

/** 오늘 물 줄 화분. 많이 밀린 것이 위로 온다. */
export function dueToday({ members, plants }, today) {
  return plants
    .map((plant) => ({ plant, who: onDuty(members, plant.turn, today), late: daysBetween(dueDay(plant, today), today) }))
    .filter((d) => d.late >= 0)
    .sort((a, b) => b.late - a.late)
}
