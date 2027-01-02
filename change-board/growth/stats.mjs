// A/B 시험을 언제, 어떻게 읽나 — 셈만 한다(파일 · 네트워크 · 모델을 쓰지 않음).
//
// 다루는 것은 「한 사람이 했나 안 했나」(가입 비율 같은 것)를 두 안끼리 견주는 것뿐이다. 평균 · 세 안 이상 · 여러 지표 · 도중에 멈추는 검정이
// 필요해지면 이 파일을 키우지 말고 실험 도구로 옮긴다(contracts/README.md 「다른 도구로 바꾸기」).
//
// - 필요한 사람 수는 시험을 시작하기 전에 정한다. 그 수와 정한 날수를 모두 채우기 전에는 무엇이 높아 보이든 「아직 모름」이다.
// - 채운 뒤 처음 읽은 결과로 한 번만 정한다. 날마다 보다가 차이가 날 때 멈추면 우연을 이긴 것으로 잘못 읽는다.
// - 두 안을 본 사람 수가 반반에서 크게 벗어나면 결과를 읽지 않는다(나누는 곳이나 모으는 곳이 고장 난 것).
const Z = 1.959964, POWER = 0.841621 // 양쪽 5% · 열에 여덟 번 알아봄

function erfc(x) {
  const z = Math.abs(x), t = 1 / (1 + z / 2)
  const terms = [-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587, -0.82215223, 0.17087277]
  const r = t * Math.exp(-z * z + terms.reduceRight((sum, c) => c + t * sum, 0))
  return x >= 0 ? r : 2 - r
}
const twoSided = (z) => erfc(Math.abs(z) / Math.SQRT2)
const round = (v) => Math.round(v * 1e4) / 1e4

/** 반반으로 나눴는데 이만큼 벗어날 확률(카이제곱 · 자유도 1). */
export const splitP = (a, b) => (a + b ? twoSided((a - b) / Math.sqrt(a + b)) : 1)

/** 한 안에 필요한 사람 수 — 지금 비율 baseline 이 baseline + lift 가 되는 차이를 열에 여덟 번 알아보는 수. */
export function needPerVariant(baseline, lift) {
  const p = baseline, q = baseline + lift, mid = (p + q) / 2
  if (!(p > 0 && p < 1 && q > 0 && q < 1 && lift)) throw new RangeError('비율은 0과 1 사이, 차이는 0이 아니어야 함')
  return Math.ceil((Z * Math.sqrt(2 * mid * (1 - mid)) + POWER * Math.sqrt(p * (1 - p) + q * (1 - q))) ** 2 / lift ** 2)
}

// 모두 채운 뒤의 견줌 — 비율 · 차이 · 차이의 범위와, 그 차이를 우연으로 보기 어려운지.
function compare(a, b, numbers) {
  const pa = a.done / a.seen, pb = b.done / b.seen, diff = pb - pa
  const half = Z * Math.sqrt(pa * (1 - pa) / a.seen + pb * (1 - pb) / b.seen)
  const all = (a.done + b.done) / (a.seen + b.seen), spread = Math.sqrt(all * (1 - all) * (1 / a.seen + 1 / b.seen))
  const sure = spread > 0 && twoSided(diff / spread) < 0.05
  return {
    verdict: !sure ? 'no-clear-difference' : diff > 0 ? 'higher' : 'lower',
    numbers: { ...numbers, aRate: round(pa), bRate: round(pb), diff: round(diff), low: round(diff - half), high: round(diff + half) },
    need: null,
  }
}

/**
 * 시험의 두 안. a · b = { seen: 본 사람, done: 마친 사람 } → { verdict, numbers, need }
 * verdict: unknown 아직 모름 · broken-split 나뉜 수가 이상함 · higher B 가 나음 · lower A 가 나음 · no-clear-difference 차이를 확인하지 못함
 * 아직 모를 때는 비율과 차이를 내지 않는다. 본 사람이 미리 이긴 쪽을 고르지 않게.
 */
export function judge(a, b, { perVariant, minDays, days }) {
  const numbers = { aSeen: a.seen, aDone: a.done, bSeen: b.seen, bDone: b.done, perVariant }
  const need = { perVariant: Math.max(0, perVariant - Math.min(a.seen, b.seen)), days: Math.max(0, minDays - days) }
  if (a.seen + b.seen >= 100 && splitP(a.seen, b.seen) < 0.001) return { verdict: 'broken-split', numbers, need: null }
  if (need.perVariant || need.days) return { verdict: 'unknown', numbers, need }
  return compare(a, b, numbers)
}

/**
 * 시험 없이 바꾼 것의 앞(before)과 뒤(after). 반반으로 나눈 것이 아니므로 나뉜 수는 보지 않는다.
 * 앞의 기록은 더 모을 수 없다. 앞이 적은 만큼 뒤를 더 모으고, 앞이 필요한 수의 반도 안 되면 need 없이 unknown(견줄 수 없음)이다.
 * 다른 이유로 달라졌을 수 있다는 말은 부르는 쪽이 늘 함께 보인다.
 */
export function judgeBeforeAfter(before, after, { perVariant, minDays, days }) {
  const numbers = { aSeen: before.seen, aDone: before.done, bSeen: after.seen, bDone: after.done, perVariant }
  const room = 2 / perVariant - 1 / before.seen
  if (!(before.seen > 0) || room <= 0) return { verdict: 'unknown', numbers, need: null }
  const need = { perVariant: Math.max(0, Math.ceil(1 / room) - after.seen), days: Math.max(0, minDays - days) }
  return need.perVariant || need.days ? { verdict: 'unknown', numbers, need } : compare(before, after, numbers)
}
