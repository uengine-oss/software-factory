// 당번표 화면의 조각. 셈은 rota.mjs 가 하고 여기서는 HTML 로 옮기기만 한다.
import { html, roster } from './pages.mjs'
import { dueDay, dueToday, WEEK, weekBoard } from './rota.mjs'

const people = (group) => group.members.map((m) => m.name)
const tag = (group, who) => html`<b class="tag p${who < 0 ? 0 : (who % 6) + 1}">${who < 0 ? '모두 쉬는 날' : group.members[who].name}</b>`

function todayList(group, me, today) {
  const due = dueToday(group, today)
  if (!due.length) return html`<p class="quiet">오늘은 물 줄 화분이 없어요.</p>`
  return html`<ul class="today-list">${due.map(({ plant, who, late }) => html`<li>
  <div><strong>${plant.name}</strong><span>${!plant.last ? '마지막으로 물 준 날을 입력하지 않았어요' : late ? `물 줄 날이 ${late}일 지났어요` : '오늘 물 줄 날이에요'}</span></div>
  ${tag(group, who)}
  <form method="post" action="/water"><input type="hidden" name="plant" value="${plant.id}"><input type="hidden" name="seen" value="${plant.last}"><button class="${who === me ? 'go' : 'plain'}" aria-label="${plant.name} 물 줬어요">물 줬어요</button></form>
</li>`)}</ul>`
}

const plantList = (group, today) => html`<ul class="rows">${group.plants.map((p) => html`<li>
  <div><strong>${p.name}</strong><span>${p.every}일마다 물 주기 · 다음 물 줄 날: ${dueDay(p, today)}</span></div>
  <details><summary>화분 삭제</summary><form method="post" action="/plants/remove"><input type="hidden" name="plant" value="${p.id}"><button class="plain" aria-label="${p.name} 삭제하기">삭제하기</button></form></details>
</li>`)}</ul>`

const memberList = (group) => html`<ul class="rows">${group.members.map((m, i) => html`<li>${tag(group, i)}<span>${m.rest.length ? `쉬는 요일: ${m.rest.map((d) => WEEK[d]).join(' · ')}` : '쉬는 요일 없음'}</span></li>`)}</ul>`

const restBoxes = (member) => WEEK.map((day, i) => html`<label><input type="checkbox" name="rest" value="${i}"${member.rest.includes(i) && html` checked`}>${day}</label>`)

/** views/board.html 에 끼울 것 */
export const boardParts = (group, me, today, home) => ({
  group: group.name,
  today,
  due: group.plants.length ? todayList(group, me, today) : html`<p class="quiet">아직 등록한 화분이 없어요. 화분을 직접 등록하거나 <a href="/import">파일에서 가져오기</a>를 눌러 주세요.</p>`,
  week: group.plants.length > 0 && html`<figure class="board">${roster({ ...weekBoard(group, today), people: people(group) })}</figure>`,
  plants: group.plants.length > 0 && html`<details class="fold"><summary>등록한 화분 ${group.plants.length}개</summary>${plantList(group, today)}<p><a href="/plants.csv">plants.csv 내려받기</a></p></details>`,
  members: memberList(group),
  rest: restBoxes(group.members[me]),
  invite: `「${group.name}」에서 화분에 물 줄 당번을 함께 맡아요.\n이 주소를 열고 별명과 비밀번호만 정하면 모둠에 들어갈 수 있어요.\n${home}/join?invite=${group.invite}`,
})
