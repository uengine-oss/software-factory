// 화면 글 틀(views/*.html)에 자료를 끼운다. {{이름}} 은 안전하게 바꿔 넣고, {{{이름}}} 은 이 파일이 만든 HTML 만 그대로 넣는다.
import { readFile } from 'node:fs/promises'

const VIEWS = new URL('../views/', import.meta.url)
const SAFE = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
export const text = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => SAFE[c])

const fill = (view, data) => view
  .replace(/\{\{\{(\w+)\}\}\}/g, (_, k) => data[k] ?? '')
  .replace(/\{\{(\w+)\}\}/g, (_, k) => text(data[k]))

export async function page(name, data) {
  const [frame, body] = await Promise.all(['layout', name].map((n) => readFile(new URL(n + '.html', VIEWS), 'utf8')))
  return fill(frame, { ...data, page: name, body: fill(body, data) })
}

const STATE = { done: '줬어요', today: '오늘', next: '예정' }

export function roster({ days, today, plants }) {
  const head = days.map((d, i) => `<th scope="col"${i === today ? ' class="today"' : ''}>${text(d)}${i === today ? '<span>오늘</span>' : ''}</th>`).join('')
  const people = [...new Set(plants.flatMap((p) => Object.values(p.turns).map((t) => t[0])))].sort()
  const rows = plants.map((p) => `<tr><th scope="row">${text(p.name)}</th>${days.map((_, i) => {
    const turn = p.turns[i]
    return `<td${i === today ? ' class="today"' : ''}>${turn ? `<span class="tag p${people.indexOf(turn[0]) + 1} ${turn[1]}">${text(turn[0])}<i>${STATE[turn[1]]}</i></span>` : ''}</td>`
  }).join('')}</tr>`).join('')
  return `<table class="roster"><caption class="sr">이번 주 당번표 보기</caption><thead><tr><th scope="col" class="corner">화분</th>${head}</tr></thead><tbody>${rows}</tbody></table>`
}
