// 만들어 둔 사이트(.vitepress/dist)를 이 컴퓨터에서만 연다. vitepress preview 는 같은 망의 다른 컴퓨터에도 열리므로 쓰지 않는다.
// 확장자 없는 주소(/blog/글)와 404 를 GitHub Pages 처럼 다룬다.
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname, join, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const TYPES = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.xml': 'application/xml', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.mp4': 'video/mp4' }

export function start({ dist, base = '/', port = 4340 }) {
  async function find(path) {
    if (!path.startsWith(base)) return
    const rest = path.slice(base.length)
    const tries = rest === '' || rest.endsWith('/') ? [rest + 'index.html'] : [rest, rest + '.html']
    for (const name of tries) {
      const file = join(dist, name)
      if (!file.startsWith(dist + sep)) return
      const body = await readFile(file).catch(() => null)
      if (body) return { body, type: TYPES[extname(file)] ?? 'application/octet-stream' }
    }
  }
  const server = createServer(async (req, res) => {
    // localhost 로 열면 반응을 모으는 수집기가 다른 사이트로 본다. 알려 준 주소로 보낸다
    if (req.headers.host === `localhost:${server.address().port}`) return res.writeHead(302, { location: `http://127.0.0.1:${server.address().port}${req.url}` }).end()
    let path = ''
    try { path = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname) } catch { /* 읽을 수 없는 주소는 404 */ }
    const found = await find(path)
    const { body, type } = found ?? { body: await readFile(join(dist, '404.html')), type: 'text/html' }
    res.writeHead(found ? 200 : 404, { 'content-type': /^(image|video)/.test(type) ? type : type + '; charset=utf-8', 'cache-control': 'no-cache' })
    res.end(body)
  })
  return new Promise((done, fail) => server.once('error', fail).listen(port, '127.0.0.1', () => done(server)))
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const base = process.env.SITE_BASE || '/'
  const dist = fileURLToPath(new URL('../.vitepress/dist', import.meta.url))
  const server = await start({ dist, base, port: Number(process.env.PORT) || 4340 })
  console.log(`두잎상회 홈페이지: http://127.0.0.1:${server.address().port}${base}`)
}
