// 물당번 함께 — 서버의 시작점. 바깥 패키지 없이 Node 만으로 돈다.
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { sampleRoster } from './src/sample.mjs'
import { page, roster } from './src/pages.mjs'

const ROOT = fileURLToPath(new URL('.', import.meta.url))
// 반응 모으기(growth.js)에 알려 줄 것. GROWTH_TO 가 비어 있으면 모으지 않고 동의도 묻지 않는다.
const PLAN = JSON.parse(await readFile(join(ROOT, 'growth.plan.json'), 'utf8'))
const growth = () => ({ growthTo: process.env.GROWTH_TO ?? '', growthExperiments: PLAN.experiments.filter((e) => e.state === 'running').map((e) => e.id).join(' ') })
const TYPES = { '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml' }

async function answer(req, res) {
  const url = new URL(req.url, 'http://127.0.0.1')
  const send = (code, type, body) => {
    res.writeHead(code, { 'content-type': type + '; charset=utf-8', 'x-content-type-options': 'nosniff',
      'content-security-policy': "default-src 'self'; frame-ancestors 'none'", 'referrer-policy': 'same-origin' })
    res.end(body)
  }
  if (req.method === 'GET' && url.pathname === '/') return send(200, 'text/html', await page('home', { ...growth(), roster: roster(sampleRoster()) }))
  const file = url.pathname.match(/^\/public\/([a-z-]+\.(?:css|js|svg))$/)
  if (req.method === 'GET' && file) return send(200, TYPES[extname(file[1])], await readFile(join(ROOT, 'public', file[1])))
  return send(404, 'text/html', await page('not-found', growth()))
}

export function start(port = Number(process.env.PORT) || 4330) {
  const server = createServer((req, res) => answer(req, res).catch(() => { res.writeHead(500).end() }))
  return new Promise((done) => server.listen(port, '127.0.0.1', () => done(server)))
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const server = await start()
  console.log(`물당번 함께: http://127.0.0.1:${server.address().port}`)
}
