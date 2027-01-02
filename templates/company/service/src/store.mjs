// 저장 — 모둠과 로그인을 JSON 파일 하나에 둔다. 파일을 아는 것은 여기뿐이라, 데이터베이스로 바꿀 때는 이 파일만 고친다.
//
// - 바꿀 때마다 새 파일을 다 쓴 뒤 이름을 바꿔 끼운다. 쓰다가 끊겨도 옛 파일이 그대로 남는다.
// - 쓰기에 실패하면 메모리도 바꾸지 않는다. 화면과 파일이 어긋나지 않는다.
// - 한 프로그램만 이 파일을 쓴다는 전제다. 서버를 두 개 켜서 같은 파일을 쓰면 서로 덮어쓴다.
import { closeSync, existsSync, fsyncSync, mkdirSync, openSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'

const same = (a, b) => a.toLowerCase() === b.toLowerCase()

export function openStore(file) {
  let data = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : { v: 1, groups: {}, sessions: {} }

  function save(next) {
    mkdirSync(dirname(file), { recursive: true, mode: 0o700 })
    const fresh = openSync(file + '.new', 'w', 0o600) // 이 컴퓨터의 다른 사용자는 읽지 못한다
    try { writeFileSync(fresh, JSON.stringify(next, null, 1)); fsyncSync(fresh) } finally { closeSync(fresh) }
    renameSync(file + '.new', file)
  }
  /** 사본을 고치고, 저장까지 되면 바꿔 끼운다. 기다림(await)이 없어 두 요청이 섞이지 않는다. */
  function change(edit) {
    const next = structuredClone(data)
    const answer = edit(next)
    save(next)
    data = next
    return answer
  }
  const copy = (v) => (v === undefined ? undefined : structuredClone(v))
  const find = (from, test) => Object.values(from.groups).find(test)

  return {
    /** 이름이 이미 있으면 false */
    addGroup: (group) => !find(data, (g) => same(g.name, group.name)) && change((d) => { d.groups[group.id] = group; return true }),
    groupById: (id) => copy(data.groups[id]),
    groupByName: (name) => copy(find(data, (g) => same(g.name, name))),
    groupByInvite: (invite) => copy(find(data, (g) => g.invite === invite)),
    /** 모둠 하나만 건네 고친다. 고치는 쪽은 다른 모둠을 볼 수 없다. */
    editGroup: (id, edit) => change((d) => edit(d.groups[id])),

    addSession: (key, session, now) => change((d) => {
      for (const [k, s] of Object.entries(d.sessions)) if (s.until <= now) delete d.sessions[k]
      d.sessions[key] = session
    }),
    session: (key, now) => (data.sessions[key]?.until > now ? copy(data.sessions[key]) : undefined),
    dropSession: (key) => change((d) => { delete d.sessions[key] }),
    /** 다음 화면에서 한 번만 보일 말과 목표 */
    leaveNote: (key, note) => change((d) => { if (d.sessions[key]) d.sessions[key].note = note }),
    takeNote: (key) => (data.sessions[key]?.note ? change((d) => { const { note } = d.sessions[key]; delete d.sessions[key].note; return note }) : {}),
  }
}
