// 화분의 규칙과 plants.csv. 「물당번 기업용」과 주고받는 파일이라 규칙을 혼자 바꾸면 안 된다(README 「plants.csv」).
import { isDay } from './rota.mjs'

export const MAX_PLANTS = 200
const HEAD = 'name,every_days,last_watered'

export function nameProblem(name) {
  const length = [...name].length
  if (!name.trim() || length > 40) return '이름은 1~40자로 적어요.'
  if (/[\n\r]/.test(name)) return '이름에 줄바꿈을 넣을 수 없어요.'
  if (/^[=+@-]/.test(name)) return '이름은 = + - @ 로 시작할 수 없어요.' // 표 계산 프로그램이 수식으로 읽는다
  return ''
}
export const everyProblem = (every) => (/^\d{1,3}$/.test(every) && every > 0 && every <= 365 ? '' : '며칠마다 주는지는 1~365 사이의 숫자로 적어요.')
export const lastProblem = (last) => (last === '' || isDay(last) ? '' : '마지막으로 물 준 날은 2027-01-05 처럼 적거나 비워 두어요.')

/** 글로 적은 화분 하나 → { plant } 또는 { problem } */
export function readPlant(name, every, last) {
  const problem = nameProblem(name) || everyProblem(every) || lastProblem(last)
  return problem ? { problem } : { plant: { name, every: Number(every), last } }
}

/** 한 줄을 칸으로 나눈다. 따옴표가 어긋나면 null */
function cells(line) {
  const out = []
  const cell = /(?:"((?:[^"]|"")*)"|([^",]*))(,|$)/y
  for (;;) {
    const found = cell.exec(line)
    if (!found) return null
    out.push(found[1] === undefined ? found[2] : found[1].replaceAll('""', '"'))
    if (!found[3]) return out
  }
}

/** 파일의 내용(바이트) → { plants, problems }. 한 줄이라도 틀리면 plants 는 비어 있다. */
export function readCsv(bytes) {
  let text
  try { text = new TextDecoder('utf-8', { fatal: true }).decode(bytes) } catch { return { plants: [], problems: ['UTF-8 로 적은 파일이 아니에요.'] } }
  const [head, ...lines] = text.replace(/\r?\n$/, '').split(/\r?\n/)
  if (head !== HEAD) return { plants: [], problems: [`첫째 줄은 ${HEAD} 이어야 해요.`] }
  if (!lines.length) return { plants: [], problems: ['화분이 하나도 없어요.'] }
  if (lines.length > MAX_PLANTS) return { plants: [], problems: [`한 파일에 ${MAX_PLANTS}개까지 읽어요. 이 파일에는 ${lines.length}줄이 있어요.`] }
  const plants = []
  const problems = []
  lines.forEach((line, i) => {
    const row = cells(line)
    const { plant, problem } = row === null ? { problem: '큰따옴표의 짝이 맞지 않아요.' }
      : row.length !== 3 ? { problem: `칸이 셋이어야 하는데 ${row.length}개예요.` }
        : readPlant(...row)
    if (problem) problems.push(`${i + 2}째 줄: ${problem}`) // 첫 줄은 칸 이름이라 둘째 줄부터 센다
    else plants.push(plant)
  })
  return problems.length ? { plants: [], problems } : { plants, problems }
}

export function writeCsv(plants) {
  const quote = (name) => (/[",]/.test(name) ? `"${name.replaceAll('"', '""')}"` : name)
  return [HEAD, ...plants.map((p) => `${quote(p.name)},${p.every},${p.last}`)].join('\n') + '\n'
}
