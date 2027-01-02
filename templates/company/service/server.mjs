// 물당번 함께 — 서버의 시작점. 바깥 패키지 없이 Node 만으로 돈다.
// 여기서는 모든 요청에 똑같이 지킬 것(주소 · 머리말 · 로그인 · 양식 위조 막기)만 한다. 주소마다 하는 일은 src/routes.mjs 에 있다.
import { createServer } from 'node:http'
import { realpathSync } from 'node:fs'
import { readFile } from 'node:fs/promises'
import { extname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { growthTags, page } from './src/pages.mjs'
import { localDay } from './src/rota.mjs'
import { members, visitors } from './src/routes.mjs'
import { fingerprint, makeTries, newToken } from './src/secret.mjs'
import { openStore } from './src/store.mjs'

const ROOT = fileURLToPath(new URL('.', import.meta.url))
const PLAN = JSON.parse(await readFile(join(ROOT, 'growth.plan.json'), 'utf8'))
const TYPES = { '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml' }
const MAX_BODY = 100_000
const STAY = 30 * 24 * 60 * 60 // 로그인이 이어지는 시간(초)

/** 사람이 읽을 말과 함께 요청을 물리친다 */
class Refuse extends Error { constructor(code, title, say) { super(title); Object.assign(this, { code, title, say }) } }
const oops = ({ code, title, say }) => ({ view: 'message', code, data: { title, say } })

/** 양식에 적은 것. 올린 파일도 함께 읽는다. 너무 크면 남은 것을 버리며 끝까지 받은 뒤 알린다. */
async function readForm(req) {
  const parts = []
  let size = 0
  for await (const part of req) { size += part.length; if (size <= MAX_BODY) parts.push(part) }
  if (size > MAX_BODY) throw new Refuse(413, '파일이 너무 커요', '100KB보다 작은 파일을 올려 주세요.')
  const headers = { 'content-type': req.headers['content-type'] ?? '' }
  try { return await new Response(Buffer.concat(parts), { headers }).formData() } catch { throw new Refuse(400, '보낸 내용을 읽을 수 없어요', '이전 화면으로 돌아가 내용을 다시 보내 주세요.') }
}

/**
 * 서버를 켠다. growthTo 는 방문 기록 수집 수집기의 주소이고, 비어 있으면 모으지 않고 동의도 묻지 않는다.
 * 127.0.0.1 에서만 듣는다. 다른 컴퓨터에 열려면 먼저 README 「밖에 열기 전에」를 읽는다.
 */
export async function start({ port = Number(process.env.PORT) || 4330, dir = process.env.DATA_DIR || join(ROOT, 'data'), growthTo = process.env.GROWTH_TO ?? '', clock = () => new Date() } = {}) {
  const store = openStore(join(dir, 'muldang.json'))
  const tries = makeTries()
  const collector = /^https?:\/\/[a-z0-9.-]+(:\d+)?\/?$/i.test(growthTo) ? growthTo.replace(/\/$/, '') : ''
  const HEADERS = {
    // 스크립트와 그림은 이 서버의 것만, 보내는 곳은 수집기만 더 허락한다. 화면에 코드가 끼어들어도 돌지 않는다.
    'content-security-policy': `default-src 'self'; connect-src 'self'${collector && ' ' + collector}; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`,
    'x-content-type-options': 'nosniff',
    'referrer-policy': 'same-origin', // 초대 주소가 다른 사이트에 새지 않게
    'cross-origin-resource-policy': 'same-origin',
    'cache-control': 'no-store', // 나간 뒤 「뒤로」를 눌러도 남의 당번표가 보이지 않게
  }
  let host, home, cookie // 켠 뒤에야 번호를 안다

  /** 로그인한 사람: { key, group, at } */
  function whoIs(req) {
    const token = req.headers.cookie?.match(new RegExp(`(?:^|; *)${cookie}=([\\w-]{43})(?:;|$)`))?.[1]
    const key = token && fingerprint(token)
    const session = key && store.session(key, clock().getTime())
    const group = session && store.groupById(session.group)
    return group && { key, group, at: session.member }
  }

  async function decide(req, url, me) {
    const name = `${req.method === 'HEAD' ? 'GET' : req.method} ${url.pathname}`
    const open = Object.hasOwn(visitors, name) && visitors[name]
    const closed = Object.hasOwn(members, name) && members[name]
    if (!open && !closed) throw new Refuse(404, '찾는 화면이 없어요', '주소를 다시 확인하거나 첫 화면으로 가 주세요.')
    // 양식 위조 막기: 브라우저는 POST 마다 어느 사이트에서 보냈는지(Origin)를 적는다. 우리 화면이 아니면 읽지도 않는다.
    if (req.method === 'POST' && req.headers.origin !== home) throw new Refuse(403, '보낸 내용을 받지 않았어요', '다른 사이트에서 보낸 내용인 것 같아요. 물당번 함께 화면을 열어 다시 시도해 주세요.')
    if (closed && !me) return { to: '/login' }
    const form = req.method === 'POST' ? await readForm(req) : undefined
    const now = clock()
    const edit = me && ((fn) => store.editGroup(me.group.id, fn)) // 고칠 수 있는 것은 로그인한 사람의 모둠뿐이다
    return (open || closed)({ form, query: url.searchParams, me, edit, store, tries, home, now: now.getTime(), today: localDay(now) })
  }

  async function respond(req, res) {
    const send = (code, type, body, more) => res.writeHead(code, { 'content-type': `${type}; charset=utf-8`, ...HEADERS, ...more }).end(body)
    let me
    const show = async ({ view, code = 200, data }, goals) => send(code, 'text/html', await page(view, { ...data, me, goals, growth: growthTags(collector, PLAN, view) }))
    try {
      // 주소는 하나만 쓴다. 다른 이름을 이 컴퓨터로 돌려 놓고 부르는 공격(DNS 되묶기)도 여기서 막힌다.
      if (!req.url.startsWith('/')) throw new Refuse(400, '읽을 수 없는 주소예요', '첫 화면에서 다시 시작해 주세요.')
      if (req.headers.host === host.replace('127.0.0.1', 'localhost') && req.method === 'GET') return res.writeHead(302, { location: home + req.url }).end()
      if (req.headers.host !== host) throw new Refuse(421, '이 주소로는 열 수 없어요', `다음 주소로 접속해 주세요: ${home}`)
      const url = new URL(home + req.url)

      const file = url.pathname.match(/^\/public\/([a-z-]+\.(?:css|js|svg))$/)?.[1]
      if (file) return send(200, TYPES[extname(file)], await readFile(join(ROOT, 'public', file)).catch(() => { throw new Refuse(404, '찾는 파일이 없어요', '') }))

      me = whoIs(req)
      const answer = await decide(req, url, me)
      if (answer.view) {
        const note = answer.view === 'board' ? store.takeNote(me.key) : {}
        return await show({ ...answer, data: { ...answer.data, say: answer.data?.say ?? note.say } }, note.goals)
      }
      if (answer.csv !== undefined) return send(200, 'text/csv', answer.csv, { 'content-disposition': 'attachment; filename="plants.csv"' })

      // 여기부터는 다른 화면으로 보내는 답이다. 로그인할 때마다 열쇠를 새로 만들고 앞의 것은 버린다.
      const more = { location: answer.to }
      let key = me?.key
      if ((answer.login || answer.logout) && key) store.dropSession(key)
      if (answer.login) {
        const token = newToken()
        key = fingerprint(token)
        store.addSession(key, { ...answer.login, until: clock().getTime() + STAY * 1000 }, clock().getTime())
        more['set-cookie'] = `${cookie}=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=${STAY}`
      }
      if (answer.logout) more['set-cookie'] = `${cookie}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0`
      if (answer.say || answer.goals?.length) store.leaveNote(key, { say: answer.say, goals: answer.goals })
      return res.writeHead(303, { ...HEADERS, ...more }).end()
    } catch (error) {
      if (res.headersSent || res.destroyed) return
      if (!(error instanceof Refuse)) console.error(error)
      await show(oops(error instanceof Refuse ? error : { code: 500, title: '서비스에 문제가 생겼어요', say: '조금 뒤에 다시 해 보세요.' }))
    }
  }

  const server = createServer({ requestTimeout: 30_000 }, respond)
  await new Promise((done, fail) => server.once('error', fail).listen(port, '127.0.0.1', done))
  ;({ host, origin: home } = new URL(`http://127.0.0.1:${server.address().port}`))
  cookie = `muldang_${server.address().port}` // 쿠키는 포트를 가리지 않는다. 미리 보기를 여럿 켜도 로그인이 섞이지 않게 이름을 나눈다
  return server
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const server = await start()
    console.log(`물당번 함께: http://127.0.0.1:${server.address().port}`)
  } catch (error) {
    if (error.code !== 'EADDRINUSE') throw error
    console.error(`다른 프로그램이 ${error.port}번 포트를 쓰고 있어요. PORT=<다른 번호> 로 실행해 주세요.`)
    process.exit(1)
  }
}
