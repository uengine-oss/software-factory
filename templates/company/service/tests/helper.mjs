// 시험마다 빈 폴더와 빈 번호로 서버를 하나 켠다. 쓰던 자료(data/)는 건드리지 않는다.
import { mkdtempSync, rmSync } from 'node:fs'
import { request } from 'node:http'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { start } from '../server.mjs'

export async function open(t, options = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'muldang-'))
  const now = { value: new Date(2027, 0, 6, 9) } // 수요일 아침
  const server = await start({ port: 0, dir, growthTo: '', clock: () => now.value, ...options })
  const { port } = server.address()
  t.after(() => { server.closeAllConnections(); server.close(); rmSync(dir, { recursive: true, force: true }) })
  return { home: `http://127.0.0.1:${port}`, port, dir, file: join(dir, 'muldang.json'), now, visitor: () => visitor(port) }
}

/** 브라우저 한 대. 쿠키를 지니고, 양식은 우리 화면에서 보낸 것처럼 Origin 을 적는다. */
function visitor(port) {
  const home = `http://127.0.0.1:${port}`
  const me = { cookie: '' }
  me.send = (method, path, { body, headers } = {}) => new Promise((done, fail) => {
    const all = { ...(me.cookie && { cookie: me.cookie }), ...(method === 'POST' && { origin: home }), ...headers }
    if (!all.origin) delete all.origin
    const req = request({ host: '127.0.0.1', port, method, path, headers: all }, async (res) => {
      const parts = []
      for await (const part of res) parts.push(part)
      const set = res.headers['set-cookie']?.[0]
      if (set) me.cookie = set.split(';')[0]
      done({ code: res.statusCode, headers: res.headers, to: res.headers.location, setCookie: set, text: Buffer.concat(parts).toString() })
    })
    req.on('error', fail)
    req.end(body)
  })
  me.get = (path, headers) => me.send('GET', path, { headers })
  me.post = (path, fields, headers) => me.send('POST', path, { body: new URLSearchParams(fields).toString(), headers: { 'content-type': 'application/x-www-form-urlencoded', ...headers } })
  me.upload = async (path, content) => {
    const form = new FormData()
    form.set('file', new File([content], 'plants.csv', { type: 'text/csv' }))
    const made = new Response(form)
    return me.send('POST', path, { body: Buffer.from(await made.arrayBuffer()), headers: { 'content-type': made.headers.get('content-type') } })
  }
  me.signup = (group, nick = '가람', password = 'watering-can') => me.post('/signup', { group, nick, password })
  me.board = async () => (await me.get('/board')).text
  me.invite = async () => (await me.board()).match(/\/join\?invite=([\w-]+)/)[1]
  me.join = async (invite, nick, password = 'watering-can') => me.post('/join', { invite, nick, password })
  return me
}

/** 당번표에서 「물 줬어요」 양식에 숨은 값 */
export const waterForm = (board, plant) => {
  const row = board.split('<li>').find((li) => li.includes(`<strong>${plant}</strong>`) && li.includes('name="seen"'))
  return row && { plant: row.match(/name="plant" value="([^"]+)"/)[1], seen: row.match(/name="seen" value="([^"]*)"/)[1] }
}
