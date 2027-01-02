// 주소마다 하는 일. 답은 넷 가운데 하나다:
//   { view, data, code } 화면 · { to, say, goals } 다른 화면으로 · { csv } 파일 · { login, … } 로그인 열쇠를 줌
// members 아래의 것은 로그인한 사람만 부른다. 모둠은 늘 로그인에서 얻은 me.group 이고, 양식이 보낸 번호로 모둠을 고르지 않는다.
import { randomUUID } from 'node:crypto'
import { boardParts } from './board.mjs'
import { html, roster } from './pages.mjs'
import { MAX_PLANTS, readCsv, readPlant, writeCsv } from './plants.mjs'
import { water } from './rota.mjs'
import { sampleRoster } from './sample.mjs'
import { checkPassword, hashPassword, newToken } from './secret.mjs'

const MAX_MEMBERS = 12
const word = (form, key) => { const v = form.get(key); return typeof v === 'string' ? v : '' }
const name = (form, key) => word(form, key).normalize('NFC').trim().replace(/\s+/g, ' ')
// 보이지 않는 글자를 막아, 눈으로 구별되지 않는 이름을 만들지 못하게 한다.
const shortName = (what, v) => (v && [...v].length <= 20 && !/\p{C}/u.test(v) ? '' : `${what} 1~20자로 적어 주세요.`)
const passwordProblem = (v) => (v.length >= 8 && v.length <= 200 ? '' : '비밀번호는 8자 이상으로 적어 주세요.')
const error = (say) => say && html`<p class="error" role="alert">${say}</p>`
const notFound = { view: 'message', code: 404, data: { title: '찾는 화면이 없어요', say: '주소를 다시 확인하거나 첫 화면으로 가 주세요.' } }
const badInvite = { view: 'message', code: 404, data: { title: '초대 주소가 맞지 않아요', say: '초대 주소가 바뀌었을 수 있어요. 모둠에 있는 사람에게 새 초대 주소를 요청해 주세요.' } }

const newMember = async (nick, password) => ({ name: nick, password: await hashPassword(password), rest: [] })
/**
 * 화분을 더한다 → { added, goals } 또는 { problem }. 모둠에 이미 있는 이름은 더하지 않는다.
 * 고치는 그 순간의 모둠(group)을 보고 정한다. 둘이 함께 보내도 200개를 넘거나 먼저 적은 것이 지워지지 않는다.
 */
function addPlants(group, plants) {
  const names = new Set(group.plants.map((p) => p.name))
  const fresh = plants.filter((p) => !names.has(p.name))
  if (group.plants.length + fresh.length > MAX_PLANTS) return { problem: `화분은 ${MAX_PLANTS}개까지 등록할 수 있어요. 현재 ${group.plants.length}개가 있고, 새 화분까지 합치면 한도를 넘어요. 새 화분은 등록하지 않았어요.` }
  for (const plant of fresh) group.plants.push({ id: randomUUID(), ...plant, turn: group.plants.length % group.members.length, log: [] })
  const first = !group.planted && fresh.length > 0 // 이 모둠의 첫 화분
  if (first) group.planted = true
  return { added: fresh.length, goals: first ? ['first-plant'] : [] }
}

export const visitors = {
  'GET /': () => ({ view: 'home', data: { roster: roster(sampleRoster(), '이번 주 당번표 보기') } }),

  // 가입 화면은 두 가지다(growth.plan.json 의 signup-steps). 서버는 늘 한 화면(A)을 보내고, 나누는 일(B)은 public/app.js 가 한다.
  'GET /signup': ({ me }) => (me ? { to: '/board' } : { view: 'signup', data: { step: 1 } }),
  'POST /signup': async ({ form, store }) => {
    const group = name(form, 'group')
    const nick = name(form, 'nick')
    const password = word(form, 'password')
    const again = (step, say) => ({ view: 'signup', code: 422, data: { group, nick, step, error: error(say) } })
    const wrong = shortName('모둠 이름은', group)
    if (wrong) return again(1, wrong)
    const wrong2 = shortName('별명은', nick) || passwordProblem(password)
    if (wrong2) return again(2, wrong2)
    const made = { id: randomUUID(), name: group, invite: newToken(), members: [await newMember(nick, password)], plants: [], planted: false }
    if (!store.addGroup(made)) return again(1, '이미 있는 모둠 이름이에요. 다른 이름을 적어 주세요.')
    return { login: { group: made.id, member: 0 }, to: '/board', say: '모둠을 만들었어요.', goals: ['signup-done'] }
  },

  'GET /join': ({ query, store }) => {
    const group = store.groupByInvite(query.get('invite') ?? '')
    return group ? { view: 'join', data: { group: group.name, invite: group.invite } } : badInvite
  },
  'POST /join': async ({ form, store }) => {
    const invite = word(form, 'invite')
    const group = store.groupByInvite(invite)
    if (!group) return badInvite
    const nick = name(form, 'nick')
    const again = (say) => ({ view: 'join', code: 422, data: { group: group.name, invite, nick, error: error(say) } })
    const wrong = shortName('별명은', nick) || passwordProblem(word(form, 'password'))
    if (wrong) return again(wrong)
    const member = await newMember(nick, word(form, 'password'))
    // 비밀번호를 셈하는 사이에 달라졌을 수 있으므로 넣을 때 다시 본다.
    const { at, problem } = store.editGroup(group.id, (g) => {
      if (g.invite !== invite) return { problem: '초대 주소가 바뀌었어요. 모둠에 있는 사람에게 새 초대 주소를 요청해 주세요.' }
      if (g.members.length >= MAX_MEMBERS) return { problem: `한 모둠에는 ${MAX_MEMBERS}명까지 들어갈 수 있어요. 이미 다 찼으니 초대한 사람에게 알려 주세요.` }
      if (g.members.some((m) => m.name.toLowerCase() === nick.toLowerCase())) return { problem: '이 모둠에 같은 별명이 있어요. 다른 별명을 적어 주세요.' }
      return { at: g.members.push(member) - 1 }
    })
    return problem ? again(problem) : { login: { group: group.id, member: at }, to: '/board', say: `「${group.name}」에 들어왔어요.` }
  },

  'GET /login': ({ me }) => (me ? { to: '/board' } : { view: 'login' }),
  'POST /login': async ({ form, store, tries, now }) => {
    const [group, nick] = [name(form, 'group').slice(0, 40), name(form, 'nick').slice(0, 40)]
    const again = (code, say) => ({ view: 'login', code, data: { group, nick, error: error(say) } })
    const key = JSON.stringify([group.toLowerCase(), nick.toLowerCase()])
    if (!tries.allow(key, now)) return again(429, '비밀번호를 5번 틀려서 5분 동안 로그인할 수 없어요. 5분 뒤에 다시 해 보세요.')
    const found = store.groupByName(group)
    const at = found ? found.members.findIndex((m) => m.name.toLowerCase() === nick.toLowerCase()) : -1
    // 무엇이 틀렸는지 나누어 말하지 않는다. 어떤 모둠과 별명이 있는지 알려 주지 않기 위해서다.
    if (!await checkPassword(word(form, 'password').slice(0, 200), found?.members[at]?.password)) return again(401, '모둠 이름, 별명, 비밀번호 중 맞지 않는 것이 있어요. 다시 확인해 주세요.')
    tries.clear(key)
    return { login: { group: found.id, member: at }, to: '/board' }
  },

  'GET /import': ({ me }) => ({ view: me ? 'import' : 'import-guest' }),
}

export const members = {
  'POST /logout': () => ({ logout: true, to: '/' }),

  'GET /board': ({ me, today, home }) => ({ view: 'board', data: boardParts(me.group, me.at, today, home) }),

  'POST /water': ({ form, me, today, edit }) => {
    const { done, plant } = edit((g) => water(g, { plantId: word(form, 'plant'), seen: word(form, 'seen'), by: me.at, today }))
    if (!plant) return notFound
    return { to: '/board', say: done ? `「${plant.name}」 화분에 물을 준 것으로 기록했어요.` : `「${plant.name}」 화분에는 이미 물을 준 기록이 있어요.` }
  },

  'POST /plants': ({ form, today, edit }) => {
    const { plant, problem } = readPlant(name(form, 'name'), word(form, 'every').trim(), word(form, 'last'))
    if (problem) return { to: '/board', say: problem }
    if (plant.last > today) return { to: '/board', say: '마지막으로 물 준 날이 미래 날짜라 화분을 등록하지 않았어요. 오늘이나 그 이전 날짜를 적어 주세요.' }
    const done = edit((g) => addPlants(g, [plant]))
    return { to: '/board', goals: done.goals, say: done.problem ?? (done.added ? `「${plant.name}」 화분을 등록했어요.` : '같은 이름의 화분이 있어 등록하지 않았어요. 다른 이름을 적어 주세요.') }
  },
  'POST /plants/remove': ({ form, edit }) => {
    const gone = edit((g) => {
      const at = g.plants.findIndex((p) => p.id === word(form, 'plant'))
      return at < 0 ? undefined : g.plants.splice(at, 1)[0]
    })
    return gone ? { to: '/board', say: `「${gone.name}」 화분을 목록에서 삭제했어요.` } : notFound
  },

  'POST /rest': ({ form, me, edit }) => {
    const rest = [...new Set(form.getAll('rest'))].filter((d) => /^[0-6]$/.test(d)).map(Number).sort()
    edit((g) => { g.members[me.at].rest = rest })
    return { to: '/board', say: '쉬는 요일을 저장했어요.' }
  },
  'POST /invite': ({ edit }) => {
    edit((g) => { g.invite = newToken() })
    return { to: '/board', say: '초대 주소를 바꿨어요. 이전 초대 주소는 이제 열리지 않아요.' }
  },

  'POST /import': async ({ form, edit }) => {
    const file = form.get('file')
    const { plants, problems } = file?.size ? readCsv(await file.arrayBuffer()) : { plants: [], problems: ['파일을 골라 주세요.'] }
    const done = problems.length ? {} : edit((g) => addPlants(g, plants))
    if (done.problem) problems.push(done.problem)
    if (problems.length) {
      const more = problems.length - 5
      return { view: 'import', code: 422, data: { error: html`<div class="error" role="alert"><p>화분을 하나도 가져오지 못했어요. 아래에서 이유를 확인해 주세요.</p><ul>${problems.slice(0, 5).map((p) => html`<li>${p}</li>`)}${more > 0 && html`<li>이 밖에도 고쳐야 할 행이 ${more}개 있어요.</li>`}</ul></div>` } }
    }
    // 이름이 같은 화분은 다시 가져온 것으로 보고 그대로 둔다.
    const kept = plants.length - done.added
    return { to: '/board', goals: done.goals, say: `화분 ${done.added}개를 가져왔어요.${kept ? ` 같은 이름으로 등록된 화분 ${kept}개는 가져오지 않았어요.` : ''}` }
  },
  'GET /plants.csv': ({ me }) => ({ csv: writeCsv(me.group.plants) }),
}
