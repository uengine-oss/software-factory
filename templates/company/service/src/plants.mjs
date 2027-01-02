// 화분의 규칙과 plants.csv. 「물당번 기업용」과 주고받는 파일이라 규칙을 혼자 바꾸면 안 된다(README 「plants.csv」).
import { isDay } from './rota.mjs'

export const MAX_PLANTS = 200
const HEAD = 'name,every_days,last_watered'

export function nameProblem(name) {
  const length = [...name].length
  if (!name.trim() || length > 40) return '화분 이름은 1~40자로 적어 주세요.'
  if (/[\n\r]/.test(name)) return '화분 이름에 줄바꿈이 있어요. 줄바꿈을 지워 주세요.'
  if (/^[=+@-]/.test(name)) return '화분 이름은 = + - @ 기호로 시작할 수 없어요. 첫 글자를 바꿔 주세요.' // 표 계산 프로그램이 수식으로 읽는다
  return ''
}
export const everyProblem = (every) => (/^\d{1,3}$/.test(every) && every > 0 && every <= 365 ? '' : '물을 며칠마다 주는지 1~365 사이의 숫자로 적어 주세요.')
export const lastProblem = (last) => (last === '' || isDay(last) ? '' : '마지막으로 물 준 날은 2027-01-05처럼 적어 주세요. 모르면 비워 둬도 돼요.')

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
  try { text = new TextDecoder('utf-8', { fatal: true }).decode(bytes) } catch { return { plants: [], problems: ['파일의 글자를 읽을 수 없어요. 엑셀에서 항목을 쉼표로 나누고 한글도 저장할 수 있는 「CSV UTF-8」 형식을 골라 다시 저장해 주세요.'] } }
  const [head, ...lines] = text.replace(/\r?\n$/, '').split(/\r?\n/)
  if (head !== HEAD) return { plants: [], problems: [`첫 행의 열 이름 3개를 ${HEAD}로 적어 주세요.`] }
  if (!lines.length) return { plants: [], problems: ['파일에 화분 정보가 없어요. 열 이름이 있는 첫 행 아래에 화분 정보를 적어 주세요.'] }
  if (lines.length > MAX_PLANTS) return { plants: [], problems: [`한 파일에는 화분을 ${MAX_PLANTS}개까지 담을 수 있어요. 이 파일에는 ${lines.length}개 행이 있어요. 파일을 나눠 주세요.`] }
  const plants = []
  const problems = []
  lines.forEach((line, i) => {
    const row = cells(line)
    const { plant, problem } = row === null ? { problem: '큰따옴표의 짝이 맞지 않아요. 여는 따옴표와 닫는 따옴표를 맞춰 주세요.' }
      : row.length !== 3 ? { problem: `열이 ${row.length}개예요. 화분 이름, 물을 주는 간격(일), 마지막으로 물 준 날을 적는 열 3개로 맞춰 주세요.` }
        : readPlant(...row)
    if (problem) problems.push(`${i + 2}번째 행: ${problem}`) // 첫 행은 열 이름이라 둘째 행부터 센다
    else plants.push(plant)
  })
  return problems.length ? { plants: [], problems } : { plants, problems }
}

export function writeCsv(plants) {
  const quote = (name) => (/[",]/.test(name) ? `"${name.replaceAll('"', '""')}"` : name)
  return [HEAD, ...plants.map((p) => `${quote(p.name)},${p.every},${p.last}`)].join('\n') + '\n'
}
