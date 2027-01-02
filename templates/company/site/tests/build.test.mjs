// 사이트를 두 번 만들어(게시용 · 이 컴퓨터용) 나온 파일을 본다.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, relative, sep } from 'node:path'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { start } from '../tools/preview.mjs'

const ROOT = fileURLToPath(new URL('..', import.meta.url))
const plan = JSON.parse(readFileSync(join(ROOT, 'growth.plan.json'), 'utf8'))
const site = JSON.parse(readFileSync(join(ROOT, 'data/site.json'), 'utf8'))
const all = (text, pattern) => [...text.matchAll(pattern)].map((m) => m[1])
const kept = mkdtempSync(join(tmpdir(), 'site-build-'))
let published, local

/** 빌드하고 { 주소: HTML } 로 돌려준다. */
function build(name, env) {
  const dist = join(kept, name)
  const clean = Object.fromEntries(Object.entries(process.env).filter(([k]) => !['SITE_BASE', 'SITE_URL', 'SERVICE_URL', 'GROWTH_TO', 'NODE_TEST_CONTEXT'].includes(k)))
  execFileSync(process.execPath, [join(ROOT, 'node_modules/vitepress/bin/vitepress.js'), 'build', '--outDir', dist], { cwd: ROOT, env: { ...clean, ...env }, stdio: 'pipe' })
  const files = readdirSync(dist, { recursive: true, withFileTypes: true }).filter((f) => f.isFile()).map((f) => relative(dist, join(f.parentPath ?? f.path, f.name)).split(sep).join('/'))
  const pages = Object.fromEntries(files.filter((f) => f.endsWith('.html') && f !== '404.html').map((f) => ['/' + f.replace(/(^|\/)index\.html$/, '$1').replace(/\.html$/, ''), readFileSync(join(dist, f), 'utf8')]))
  return { dist, files, pages }
}

before(() => {
  published = build('published', { SITE_BASE: '/my-site/', SITE_URL: 'https://example.com/my-site/', SERVICE_URL: '', GROWTH_TO: '' })
  local = build('local', { GROWTH_TO: 'http://127.0.0.1:4350' })
})
after(() => rmSync(kept, { recursive: true, force: true }))

test('게시용 빌드는 반응을 모으지 않고, 이 컴퓨터의 주소가 남지 않는다', () => {
  for (const [url, html] of [...Object.entries(published.pages), ['404', readFileSync(join(published.dist, '404.html'), 'utf8')]]) {
    assert.doesNotMatch(html, /growth\.(js|css)|name="growth"/, url)
    assert.doesNotMatch(html, /127\.0\.0\.1|localhost/, url)
  }
  for (const f of published.files.filter((f) => f.startsWith('assets/') && f.endsWith('.js'))) assert.ok(!readFileSync(join(published.dist, f), 'utf8').includes(site.service), f)
  assert.match(readFileSync(join(ROOT, '.github/workflows/pages.yml'), 'utf8'), /^ +GROWTH_TO: ''$/m)
  assert.ok(published.pages['/products/service'].includes('아직 인터넷에 열지 않았어요'))
})

test('이 컴퓨터용 빌드는 쪽마다 화면 이름을 알린다', () => {
  for (const [url, html] of Object.entries(local.pages)) {
    const [page] = all(html, /<meta name="growth"[^>]* data-page="([^"]+)"/g)
    const expected = plan.pages.find((p) => p.path === '/' ? url === '/' : url.startsWith(p.path))
    assert.equal(page, expected?.id, url)
    assert.match(html, /<script src="\/growth\.js" defer/)
  }
})

test('화면의 data-growth 이름이 growth.plan.json 과 꼭 맞는다', () => {
  const used = new Set()
  for (const [url, html] of Object.entries(local.pages)) {
    const names = all(html, / data-growth="([^"]*)"/g)
    const page = plan.pages.find((p) => p.id === all(html, / data-page="([^"]+)"/g)[0])
    for (const name of names) assert.ok(page.elements.some((e) => e.id === name), `${url}: ${name} 이(가) 목록에 없음`)
    assert.equal(new Set(names).size, names.length, `${url}: 같은 이름이 두 번`)
    names.forEach((n) => used.add(n))
  }
  assert.deepEqual(plan.pages.flatMap((p) => p.elements.map((e) => e.id)).filter((id) => !used.has(id)), [], '목록에만 있고 화면에 없는 이름')
})

test('블로그와 소식의 시작 단추는 몇 번 글에서 왔는지 알린다', () => {
  assert.ok(local.pages['/blog/two-step-signup'].includes(`${site.service}/?from=site-blog.3"`))
  assert.ok(local.pages['/news/service-0-3-0'].includes(`${site.service}/?from=site-news.2"`))
})

test('끊긴 링크 · 그림 · 쪽 안의 자리가 없다', () => {
  const base = '/my-site/'
  const wrong = []
  for (const [url, html] of Object.entries(published.pages)) for (const raw of all(html, / (?:href|src|poster)="([^"]+)"/g)) {
    if (/^(https?:|mailto:|data:)/.test(raw)) continue
    const { pathname, hash } = new URL(raw, 'https://example.com' + base + url.slice(1))
    if (!pathname.startsWith(base)) { wrong.push(`${url} → ${raw} (사이트 밖)`); continue }
    const path = decodeURIComponent(pathname.slice(base.length - 1)), target = published.pages[path]
    if (target === undefined && !published.files.includes(path.slice(1))) wrong.push(`${url} → ${raw}`)
    else if (hash && !target?.includes(` id="${decodeURIComponent(hash.slice(1))}"`)) wrong.push(`${url} → ${raw} (그 자리가 없음)`)
  }
  assert.deepEqual(wrong, [])
})

test('쪽마다 제목 하나 · 서로 다른 설명 · 공유 정보 · 지어낸 회사 안내', () => {
  const seen = { title: new Set(), description: new Set() }
  for (const [url, html] of Object.entries(published.pages)) {
    const home = 'https://example.com/my-site/'
    const one = (pattern) => { const found = all(html, pattern); assert.equal(found.length, 1, `${url}: ${pattern}`); return found[0] }
    one(/<(h1)[ >]/g)
    for (const [k, text] of [['title', one(/<title>([^<]+)<\/title>/g)], ['description', one(/<meta name="description" content="([^"]+)"/g)]]) {
      assert.ok(!seen[k].has(text), `${url}: ${k} 이(가) 다른 쪽과 같음`)
      seen[k].add(text)
    }
    assert.equal(one(/<link rel="canonical" href="([^"]+)"/g), home + url.slice(1))
    const image = one(/<meta property="og:image" content="([^"]+)"/g)
    assert.match(image, /\.(png|jpg)$/)
    assert.ok(published.files.includes(image.slice(home.length)), `${url}: ${image}`)
    for (const data of all(html, /<script type="application\/ld\+json">(.*?)<\/script>/g)) assert.match(JSON.parse(data).datePublished, /^\d{4}-\d{2}-\d{2}$/)
    for (const img of all(html, /<img ([^>]*)>/g)) assert.match(img, /alt="/, url)
    assert.ok(html.includes(site.notice), url)
  }
})

test('사이트 지도에 모든 쪽이 있다', () => {
  const map = all(readFileSync(join(published.dist, 'sitemap.xml'), 'utf8'), /<loc>([^<]+)<\/loc>/g)
  assert.deepEqual(map.sort(), Object.keys(published.pages).map((url) => 'https://example.com/my-site' + url).sort())
})

test('목록은 새것이 위이고 글이 모두 있다', () => {
  for (const section of ['blog', 'news', 'tutorial']) {
    const dates = all(local.pages[`/${section}/`], /<time datetime="([^"]+)"/g)
    assert.deepEqual(dates, [...dates].sort().reverse())
    assert.equal(dates.length, Object.keys(local.pages).filter((u) => u.startsWith(`/${section}/`) && u !== `/${section}/`).length)
  }
})

test('새 버전이 있으면 내려받기 안내가 release.json 을 읽고, 없으면 만드는 법을 보인다', () => {
  assert.ok(local.pages['/products/server'].includes('java tools/Release.java'))
  const file = join(ROOT, 'data/releases.json'), kept = readFileSync(file)
  const files = ['zip', 'tar.gz'].map((kind) => ({ name: `sample-9.9.9.${kind}`, bytes: 48211034, sha256: 'a'.repeat(64) }))
  try {
    writeFileSync(file, JSON.stringify([{ v: 'release/1', version: '9.9.9', date: '2026-12-22', notes: ['새로 할 수 있는 것'], needs: [{ tool: 'java', min: '17' }, { tool: 'postgresql', min: '15' }], files }]))
    const page = build('release', {}).pages['/products/server']
    for (const text of ['9.9.9', '새로 할 수 있는 것', 'sample-9.9.9.zip', 'sample-9.9.9.tar.gz', '48MB', 'a'.repeat(64), 'PostgreSQL 15 이상', '아직 인터넷에 올리지 않았어요']) assert.ok(page.includes(text), text)
    assert.doesNotMatch(page, /java tools\/Release\.java/)
  } finally { writeFileSync(file, kept) }
})

test('미리 보기는 이 컴퓨터에서만 열리고 Pages 처럼 답한다', async (t) => {
  const server = await start({ dist: published.dist, base: '/my-site/', port: 0 })
  t.after(() => server.close())
  const { address, port } = server.address()
  assert.equal(address, '127.0.0.1')
  const get = (path) => fetch(`http://127.0.0.1:${port}${path}`)
  for (const path of ['/my-site/', '/my-site/blog/', '/my-site/blog/two-step-signup', '/my-site/sitemap.xml', '/my-site/share.png']) assert.equal((await get(path)).status, 200, path)
  for (const path of ['/', '/my-site/none', '/my-site/..%2f..%2fpackage.json', '/my-site/%E0%A4%A']) {
    const answer = await get(path)
    assert.equal(answer.status, 404, path)
    assert.ok((await answer.text()).includes('<title>404 |'), path)
  }
  const moved = await fetch(`http://localhost:${port}/my-site/blog/?a=1`, { redirect: 'manual' })
  assert.deepEqual([moved.status, moved.headers.get('location')], [302, `http://127.0.0.1:${port}/my-site/blog/?a=1`]) // 수집기는 127.0.0.1 만 받는다
})
