// 수집기 — 화면이 보낸 것을 받아 파일에 적는다. 이 컴퓨터(127.0.0.1)에서만 듣는다.
//   POST /collect   204 받음 · 400 꼴이 틀림 · 403 허락한 주소가 아님 · 413 너무 큼   (contracts/README.md 「POST /collect v1」)
//   GET  /health    200 켜져 있음
// 받은 글을 화면에 찍거나 답에 되돌려 주지 않는다. IP · 브라우저 이름 · 앞 페이지 주소는 적지 않는다.
import { createServer } from 'node:http'
import { channelOf, named, wellFormed } from './plan.mjs'
import { dayOf, openStore } from './store.mjs'

const MOST_BYTES = 200_000, MOST_ROWS = 500
const HOUR = 3600_000

// 너무 크면 null. 답을 들려주려고 조금 더 읽어 주되 담지는 않고, 끝없이 보내면 끊는다.
async function bodyOf(req) {
  const parts = []
  let size = 0
  for await (const part of req) {
    size += part.length
    if (size <= MOST_BYTES) parts.push(part)
    if (size > MOST_BYTES * 20) return null
  }
  return size > MOST_BYTES ? null : Buffer.concat(parts).toString('utf8')
}

/**
 * apps: { service: { plan: () => 목록, origins: ['http://127.0.0.1:4330'] }, … } → 아직 듣지 않는 서버
 * 주소(Origin)마다 어느 프로젝트인지 정해져 있다. 다른 프로젝트의 것이라고 적어 보내면 받지 않는다.
 */
export function createCollector({ state, apps, clock = Date.now }) {
  const stores = new Map(Object.keys(apps).map((app) => [app, openStore(state, app, 'real')]))
  const appOf = new Map(Object.entries(apps).flatMap(([app, { origins }]) => origins.map((o) => [o, app])))
  const gone = new Set() // 방금 그만둔 번호. 먼저 떠난 기록이 늦게 와도 적지 않는다

  const prune = () => { gone.clear(); for (const [app, store] of stores) store.prune(apps[app].plan().retentionDays, clock()) }

  function take(app, rows) {
    const plan = apps[app].plan(), store = stores.get(app), at = clock(), day = dayOf(at)
    let unknown = 0
    for (const { visitor } of rows.filter((r) => r.type === 'forget')) { gone.add(visitor); store.forget(visitor) }
    const keep = []
    for (const row of rows) {
      if (row.type === 'forget' || gone.has(row.visitor)) continue
      if (!named(row, plan)) { unknown += 1; continue }
      if (row.from && !channelOf(row.from, plan)) { unknown += 1; delete row.from } // 본 것은 맞으니 온 곳만 버린다
      keep.push({ ...row, at })
    }
    if (keep.length) store.add(day, keep)
    if (unknown) store.drop(day, 'unknownName', unknown)
  }

  async function answer(req, res) {
    const end = (code, headers) => res.writeHead(code, headers).end()
    if (req.method === 'GET' && req.url === '/health') return end(200)
    if (req.method !== 'POST' || req.url !== '/collect') return end(404)
    const origin = req.headers.origin, app = appOf.get(origin)
    if (!app) return end(403)
    const seen = { 'access-control-allow-origin': origin, vary: 'origin' } // 화면이 「받음」을 알 수 있게
    const tooMany = () => { stores.get(app).drop(dayOf(clock()), 'tooMany', 1); return end(413, { ...seen, connection: 'close' }) }
    const body = await bodyOf(req)
    if (body === null) return tooMany()
    let rows
    try { rows = JSON.parse(body) } catch { return end(400, seen) }
    if (!Array.isArray(rows)) return end(400, seen)
    if (rows.length > MOST_ROWS) return tooMany()
    if (!rows.every(wellFormed)) return end(400, seen)
    if (rows.some((r) => r.app !== app)) return end(403)
    take(app, rows)
    return end(204, seen)
  }

  prune()
  const timer = setInterval(prune, HOUR)
  timer.unref()
  const server = createServer((req, res) => answer(req, res).catch((e) => {
    console.error('기록하지 못함:', e.code ?? e.name) // 받은 글이 섞이지 않게 종류만
    if (!res.headersSent && !res.destroyed) res.writeHead(500).end()
  }))
  server.on('close', () => clearInterval(timer))
  return server
}
