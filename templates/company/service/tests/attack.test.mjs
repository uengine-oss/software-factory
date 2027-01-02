// 공격해 본다: 비밀번호 맞히기, 쿠키, 남의 모둠, 양식 위조, 글에 코드 넣기.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { open, waterForm } from './helper.mjs'

const login = (who, nick, password, group = '우리 집') => who.post('/login', { group, nick, password })

test('비밀번호와 열쇠는 그대로 저장하지 않는다', async (t) => {
  const { visitor, file } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  const saved = readFileSync(file, 'utf8')
  assert.ok(!saved.includes('watering-can') && !saved.includes(me.cookie.split('=')[1]))
})

test('쿠키는 스크립트가 읽지 못하고 다른 사이트에서 딸려 가지 않는다. 로그인할 때마다 새것이다', async (t) => {
  const { visitor } = await open(t)
  const me = visitor()
  const { setCookie } = await me.signup('우리 집')
  assert.match(setCookie, /; HttpOnly; SameSite=Lax; Path=\/; Max-Age=\d+$/)
  const old = me.cookie
  await login(me, '가람', 'watering-can')
  assert.notEqual(me.cookie, old)
  const thief = visitor()
  thief.cookie = old
  assert.equal((await thief.get('/board')).to, '/login') // 앞의 열쇠는 버려졌다
  const fixed = visitor()
  fixed.cookie = old.split('=')[0] + '=' + 'A'.repeat(43) // 미리 심어 둔 열쇠
  await login(fixed, '가람', 'watering-can')
  assert.ok(!fixed.cookie.endsWith('A'.repeat(43)))
})

test('나가면 훔친 쿠키도 못 쓴다. 30일이 지나도 그렇다', async (t) => {
  const { visitor, now } = await open(t)
  const [me, thief] = [visitor(), visitor()]
  await me.signup('우리 집')
  thief.cookie = me.cookie
  assert.equal((await thief.get('/board')).code, 200)
  await me.post('/logout', {})
  assert.equal((await thief.get('/board')).to, '/login')
  await login(me, '가람', 'watering-can')
  now.value = new Date(2027, 1, 6, 9)
  assert.equal((await me.get('/board')).to, '/login')
})

test('여러 번 틀리면 맞는 비밀번호도 잠시 막고, 5분 뒤에 푼다', async (t) => {
  const { visitor, now } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  const guess = visitor()
  // 한꺼번에 보내도 다섯 번까지만 견준다
  const codes = (await Promise.all(Array.from({ length: 12 }, (_, i) => login(guess, '가람', 'guess-' + i)))).map((r) => r.code).sort()
  assert.deepEqual(codes, [...Array(5).fill(401), ...Array(7).fill(429)])
  assert.equal((await login(guess, ' 가람 ', 'watering-can', '우리  집')).code, 429) // 띄어쓰기를 바꿔도 같은 사람
  assert.equal((await me.get('/board')).code, 200) // 이미 들어와 있는 사람은 그대로
  now.value = new Date(now.value.getTime() + 5 * 60 * 1000)
  assert.equal((await login(guess, '가람', 'watering-can')).code, 303)
})

test('어떤 모둠과 별명이 있는지 로그인 답으로 알 수 없다', async (t) => {
  const { visitor } = await open(t)
  await visitor().signup('우리 집')
  const say = async (nick, group) => { const r = await login(visitor(), nick, 'wrong-password', group); return [r.code, r.text.match(/role="alert">([^<]*)/)[1]] }
  const known = await say('가람', '우리 집')
  assert.deepEqual(await say('없는이', '우리 집'), known)
  assert.deepEqual(await say('가람', '없는 모둠'), known)
  assert.deepEqual(await say('__proto__', 'constructor'), known)
})

test('다른 모둠의 화분을 읽거나 고칠 수 없다', async (t) => {
  const { visitor, file } = await open(t)
  const [mine, other] = [visitor(), visitor()]
  await mine.signup('우리 집')
  await mine.post('/plants', { name: '비밀 화분', every: '3', last: '' })
  const target = waterForm(await mine.board(), '비밀 화분')
  const before = JSON.stringify(Object.values(JSON.parse(readFileSync(file, 'utf8')).groups).find((g) => g.name === '우리 집'))
  const { id, invite } = JSON.parse(before)

  await other.signup('옆집', '나래')
  await other.post('/plants', { name: '옆집 화분', every: '3', last: '' })
  const extra = { group: id, groupId: id, member: '0' } // 모둠 번호를 알아도 소용없다
  assert.equal((await other.post('/water', { ...target, ...extra })).code, 404)
  assert.equal((await other.post('/plants/remove', { plant: target.plant, ...extra })).code, 404)
  await other.post('/rest', { rest: '1', ...extra })
  await other.post('/invite', extra)
  await other.post('/plants', { name: '끼워 넣기', every: '1', last: '', ...extra })
  await other.upload('/import', 'name,every_days,last_watered\n끼워 넣기 2,1,\n')
  for (const path of ['/board', '/board?group=' + id, '/plants.csv', '/plants.csv?group=' + id, '/import']) {
    const { text } = await other.get(path)
    assert.ok(!text.includes('비밀 화분') && !text.includes('우리 집') && !text.includes(invite), path)
  }
  const after = JSON.stringify(Object.values(JSON.parse(readFileSync(file, 'utf8')).groups).find((g) => g.name === '우리 집'))
  assert.equal(after, before)
})

test('로그인하지 않으면 모둠의 것을 하나도 부를 수 없다', async (t) => {
  const { visitor, file } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  await me.post('/plants', { name: '허브', every: '1', last: '' })
  const target = waterForm(await me.board(), '허브')
  const before = readFileSync(file, 'utf8')
  const stranger = visitor()
  for (const path of ['/board', '/plants.csv']) assert.equal((await stranger.get(path)).to, '/login', path)
  for (const path of ['/water', '/plants', '/plants/remove', '/rest', '/invite', '/import', '/logout']) assert.equal((await stranger.post(path, { ...target, name: '끼움', every: '1' })).to, '/login', path)
  assert.equal(readFileSync(file, 'utf8'), before)
  for (const bad of ['', 'A', '%00', 'x'.repeat(5000)]) {
    stranger.cookie = me.cookie.split('=')[0] + '=' + bad
    assert.equal((await stranger.get('/board')).to, '/login')
  }
})

test('다른 사이트가 꾸민 양식은 받지 않는다', async (t) => {
  const { visitor, port, file } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  const before = readFileSync(file, 'utf8')
  for (const origin of ['https://evil.example', 'null', `http://127.0.0.1:${port + 1}`, `http://localhost:${port}`, `http://127.0.0.1:${port}.evil.example`, '' /* 적지 않음 */]) {
    for (const [path, fields] of [['/plants', { name: '위조', every: '1', last: '' }], ['/rest', { rest: '1' }], ['/invite', {}], ['/logout', {}], ['/login', { group: '우리 집', nick: '가람', password: 'watering-can' }], ['/signup', { group: '위조', nick: '가람', password: 'watering-can' }]]) {
      assert.equal((await me.post(path, fields, { origin })).code, 403, `${origin} ${path}`)
    }
  }
  for (const path of ['/logout', '/water', '/invite', '/rest']) assert.equal((await me.get(path)).code, 404, path) // 주소만 열어서는 바뀌지 않는다
  assert.equal(readFileSync(file, 'utf8'), before)
})

test('다른 이름으로 부르면 열지 않는다(DNS 되묶기). localhost 는 정해진 주소로 보낸다', async (t) => {
  const { visitor, home, port } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  for (const host of ['evil.example', `evil.example:${port}`, '127.0.0.1', `127.0.0.1:${port}.evil.example`]) {
    const got = await me.get('/board', { host })
    assert.equal(got.code, 421, host)
    assert.ok(!got.text.includes('우리 집'))
    assert.equal((await me.post('/invite', {}, { host, origin: `http://${host}` })).code, 421, host)
  }
  assert.equal((await me.get('//evil.example/x', { host: `localhost:${port}` })).to, `${home}//evil.example/x`)
})

test('글에 넣은 코드는 글자로만 보인다', async (t) => {
  const { visitor } = await open(t)
  const me = visitor()
  const code = '<img src=x onerror=a()>' // 이름은 40자까지
  const nick = `"'><script>a()`
  await me.signup('<b>모둠</b>', nick)
  for (const name of [code, '{{invite}}', '"><svg onload=a()>', "' autofocus onfocus=a() x='"]) await me.post('/plants', { name, every: '1', last: '' })
  const board = await me.board()
  assert.ok(board.includes('&lt;img src=x onerror=a()&gt;') && board.includes('<strong>{{invite}}</strong>'))
  assert.doesNotMatch(board, /<img src=x|<svg|<script>|<b>모둠|onfocus=a\(\) x='/)
  const places = [
    await me.post('/signup', { group: code.repeat(3), nick, password: '' }),
    await me.post('/login', { group: code, nick, password: 'x' }),
    await visitor().get('/join?invite=' + await me.invite()),
    await visitor().get('/join?invite=' + encodeURIComponent(code)),
    await me.upload('/import', `name,every_days,last_watered\n${code},x,\n${code}\n`),
    await me.get('/' + encodeURIComponent(code)),
  ]
  for (const { text } of places) assert.doesNotMatch(text, /<img src=x|<script>|<b>모둠/)
})

test('끼어든 코드가 돌지 못하게 막는 머리말이 모든 화면에 있다', async (t) => {
  const me = (await open(t)).visitor()
  for (const path of ['/', '/signup', '/login', '/없음', '/public/app.js']) {
    const { headers, text } = await me.get(encodeURI(path))
    const csp = headers['content-security-policy']
    assert.ok(csp.startsWith("default-src 'self';") && csp.includes("frame-ancestors 'none'") && csp.includes("form-action 'self'") && !csp.includes('unsafe'), path)
    assert.deepEqual([headers['x-content-type-options'], headers['referrer-policy'], headers['cache-control']], ['nosniff', 'same-origin', 'no-store'])
    if (!path.startsWith('/public')) assert.doesNotMatch(text, /<script(?![^>]*src=)|\son\w+=|style=/) // 화면 안에 코드나 모양을 적지 않는다
  }
})

test('밖의 파일을 읽거나, 너무 크거나 이상한 요청으로 넘어뜨릴 수 없다', async (t) => {
  const { visitor, home, port } = await open(t)
  const me = visitor()
  for (const path of ['/public/../server.mjs', '/public/..%2fserver.mjs', '/public/%2e%2e/data/muldang.json', '/data/muldang.json', '/growth.plan.json', '/constructor', '/public/none.js']) assert.equal((await me.get(path)).code, 404, path)
  await me.signup('우리 집')
  assert.equal((await me.upload('/import', 'x'.repeat(200_000))).code, 413)
  assert.equal((await me.send('POST', '/plants', { body: '{}', headers: { 'content-type': 'application/json' } })).code, 400)
  assert.equal((await me.send('POST', '/plants', { body: 'x', headers: { 'content-type': 'multipart/form-data; boundary=a' } })).code, 400)
  assert.equal((await me.send('DELETE', '/board')).code, 404)
  const { connect } = await import('node:net')
  await new Promise((done) => { // 보내다 마는 요청
    const wire = connect(port, '127.0.0.1', () => wire.write(`POST /login HTTP/1.1\r\nHost: 127.0.0.1:${port}\r\nOrigin: ${home}\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: 999\r\n\r\ngroup=`, () => setTimeout(() => { wire.destroy(); done() }, 50)))
  })
  assert.equal((await me.get('/board')).code, 200)
})

test('이 컴퓨터에서만 듣는다', async (t) => {
  const { start } = await import('../server.mjs')
  const { dir } = await open(t)
  const server = await start({ port: 0, dir })
  t.after(() => server.close())
  assert.equal(server.address().address, '127.0.0.1')
})
