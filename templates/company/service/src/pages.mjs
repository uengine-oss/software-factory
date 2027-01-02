// 화면 글 틀(views/*.html)의 {{이름}} 자리에 자료를 끼운다.
// 글은 늘 안전하게 바꿔 넣는다. html`…` 로 만든 것만 HTML 로 들어가므로, 깜빡 잊어도 사람이 적은 글이 코드가 되지 않는다.
import { readFile } from 'node:fs/promises'

const VIEWS = new URL('../views/', import.meta.url)
const SAFE = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
class Html { constructor(code) { this.code = code } }

const put = (v) => {
  if (v instanceof Html) return v.code
  if (Array.isArray(v)) return v.map(put).join('')
  return v === undefined || v === null || v === false ? '' : String(v).replace(/[&<>"']/g, (c) => SAFE[c])
}
/** html`<b>${이름}</b>` — 끼운 글은 안전하게 바뀐다 */
export const html = (parts, ...values) => new Html(parts.map((part, i) => part + put(values[i])).join(''))

// 한 번만 훑는다. 끼워 넣은 글에 {{…}} 가 들어 있어도 다시 바꾸지 않는다.
const fill = (view, data) => new Html(view.replace(/\{\{(\w+)\}\}/g, (_, name) => put(data[name])))

const TITLES = { home: '물당번 함께', signup: '모둠 만들기', join: '모둠에 들어가기', login: '로그인', board: '당번표', import: '파일에서 가져오기', 'import-guest': '파일에서 가져오기', message: '알림' }

const nav = (me) => (me
  ? html`<a href="/board">당번표</a><form method="post" action="/logout"><button class="link">로그아웃</button></form>`
  : html`<a href="/#how">쓰는 법</a><a href="/login">로그인</a>`)

/** 화면 하나. growth 는 방문 기록 수집에 알려 줄 것(growthTags), goals 는 방금 마친 목표. */
export async function page(name, { me, goals = [], growth, ...data } = {}) {
  const [frame, body] = await Promise.all(['layout', name].map((n) => readFile(new URL(n + '.html', VIEWS), 'utf8')))
  const title = name === 'home' ? TITLES.home : `${TITLES[name]} · 물당번 함께`
  return fill(frame, { title, nav: nav(me), growth, goals: goals.join(' '), body: fill(body, data) }).code
}

/** 방문 기록 수집에 알려 줄 것. 모으는 곳이 없거나 재지 않는 화면이면 비워 두어 스크립트를 부르지도 않는다. */
export function growthTags(to, plan, name) {
  if (!to || !plan.pages.some((p) => p.id === name)) return ''
  const running = plan.experiments.filter((e) => e.state === 'running').map((e) => e.id).join(' ')
  return html`<meta name="growth" data-app="${plan.app}" data-to="${to}" data-page="${name}" data-experiments="${running}">
<link rel="stylesheet" href="/public/growth.css">
<script src="/public/growth.js" defer></script>`
}

const STATE = { done: '물 줬어요', today: '오늘', next: '예정' }

export function roster({ days, today, people, plants }, caption = '이번 주 당번표') {
  const color = (name) => `p${people.includes(name) ? (people.indexOf(name) % 6) + 1 : 0}`
  const mark = (i) => (i === today ? html` class="today"` : '')
  const head = days.map((d, i) => html`<th scope="col"${mark(i)}>${d}${i === today && html`<span>오늘</span>`}</th>`)
  const cell = (turn) => turn && html`<span class="tag ${color(turn[0])} ${turn[1]}"><b>${turn[0]}</b><i>${STATE[turn[1]]}</i></span>`
  const rows = plants.map((p) => html`<tr><th scope="row">${p.name}</th>${days.map((_, i) => html`<td${mark(i)}>${cell(p.turns[i])}</td>`)}</tr>`)
  return html`<table class="roster"><caption class="sr">${caption}</caption><thead><tr><th scope="col" class="corner">화분</th>${head}</tr></thead><tbody>${rows}</tbody></table>`
}
