// 브라우저가 하는 그대로 서버에 묻는다.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { open, waterForm } from './helper.mjs'

test('모둠을 만들고, 나갔다가 다시 들어온다', async (t) => {
  const me = (await open(t)).visitor()
  const made = await me.signup('우리 집')
  assert.deepEqual([made.code, made.to], [303, '/board'])
  assert.match(await me.board(), /모둠을 만들었어요/)
  assert.doesNotMatch(await me.board(), /모둠을 만들었어요/) // 말은 한 번만 보인다
  await me.post('/logout', {})
  assert.equal((await me.get('/board')).to, '/login')
  assert.equal((await me.post('/login', { group: ' 우리  집 ', nick: '가람', password: 'watering-can' })).to, '/board')
  assert.match(await me.board(), /<h1>우리 집<\/h1>/)
})

test('가입에서 틀리면 적은 것은 남기고 비밀번호는 돌려주지 않는다', async (t) => {
  const { visitor } = await open(t)
  const me = visitor()
  const short = await me.signup('우리 집', '가람', 'short-1')
  assert.equal(short.code, 422)
  assert.match(short.text, /8자 이상으로/)
  assert.match(short.text, /value="우리 집"/)
  assert.match(short.text, /data-signup="2"/) // 두 단계 화면이면 틀린 단계를 연다
  assert.doesNotMatch(short.text, /short-1/)
  for (const bad of ['', '가'.repeat(21), '가\u200b람']) assert.equal((await me.signup(bad)).code, 422)
  await me.signup('우리 집')
  assert.match((await visitor().signup('우리 집')).text, /이미 있는 모둠 이름/)
})

test('초대 글로 들어와 당번을 나누고 쉬는 요일을 정한다', async (t) => {
  const { visitor } = await open(t)
  const [a, b] = [visitor(), visitor()]
  await a.signup('우리 집')
  const invite = await a.invite()
  assert.match((await b.get('/join?invite=' + invite)).text, /「우리 집」에 들어가기/)
  assert.equal((await b.join(invite, '가람')).code, 422) // 같은 별명
  assert.equal((await b.join(invite, '나래')).to, '/board')
  await a.post('/plants', { name: '허브', every: '1', last: '' })
  assert.match(await a.board(), /tag p1">가람<\/b>\s*<form/)
  await a.post('/rest', [['rest', '2'], ['rest', '2'], ['rest', '9'], ['rest', 'x']]) // 수요일
  const board = await b.board()
  assert.match(board, /쉬는 요일: 수</)
  assert.match(board, /tag p2">나래<\/b>\s*<form/)
})

test('새 초대 글로 바꾸면 앞의 주소는 열리지 않는다', async (t) => {
  const { visitor } = await open(t)
  const a = visitor()
  await a.signup('우리 집')
  const old = await a.invite()
  await a.post('/invite', {})
  assert.equal((await visitor().get('/join?invite=' + old)).code, 404)
  assert.equal((await visitor().join(old, '나래')).code, 404)
  assert.equal((await visitor().join(await a.invite(), '나래')).code, 303)
})

test('두 사람이 함께 「물 줬어요」를 눌러도 한 번만 적히고 차례도 한 번만 넘어간다', async (t) => {
  const { visitor, file } = await open(t)
  const [a, b] = [visitor(), visitor()]
  await a.signup('우리 집')
  await b.join(await a.invite(), '나래')
  await a.post('/plants', { name: '허브', every: '3', last: '' })
  const press = waterForm(await a.board(), '허브')
  await Promise.all([a.post('/water', press), b.post('/water', press)])
  const [plant] = Object.values(JSON.parse(readFileSync(file, 'utf8')).groups)[0].plants
  assert.deepEqual([plant.last, plant.turn, plant.log.length], ['2027-01-06', 1, 1])
  const says = [await a.board(), await b.board()].map((x) => x.match(/role="status">([^<]*)/)[1])
  assert.deepEqual(says.map((s) => s.includes('이미')).sort(), [false, true])
  assert.equal(waterForm(await a.board(), '허브'), undefined) // 오늘 할 일에서 빠진다
})

test('날이 지나면 밀린 날수가 보인다', async (t) => {
  const { visitor, now } = await open(t)
  const me = visitor()
  await me.signup('우리 집')
  await me.post('/plants', { name: '허브', every: '2', last: '2027-01-05' })
  assert.match(await me.board(), /오늘은 물 줄 화분이 없어요/)
  now.value = new Date(2027, 0, 10, 9)
  assert.match(await me.board(), /3일 지났어요/)
})

test('화분을 등록하고 삭제한다. 같은 이름 · 앞날 · 틀린 값은 등록하지 않는다', async (t) => {
  const me = (await open(t)).visitor()
  await me.signup('우리 집')
  const add = async (name, every, last) => { await me.post('/plants', { name, every, last }); return me.board() }
  assert.match(await add('허브', '2', ''), /「허브」 화분을 등록했어요/)
  assert.match(await add('허브', '2', ''), /같은 이름의 화분/)
  assert.match(await add('고무나무', '2', '2027-01-07'), /미래 날짜라/)
  assert.match(await add('=1+1', '2', ''), /시작할 수 없어요/)
  assert.match(await add('고무나무', '0', ''), /1~365/)
  const board = await me.board()
  assert.match(board, /등록한 화분 1개/)
  await me.post('/plants/remove', { plant: waterForm(board, '허브').plant })
  assert.match(await me.board(), /아직 등록한 화분이 없어요/)
})

const HEAD = 'name,every_days,last_watered\n'

test('화분 목록 파일을 가져오고, 내려받으면 같은 파일이다', async (t) => {
  const me = (await open(t)).visitor()
  await me.signup('우리 집')
  const csv = HEAD + '창가 몬스테라,7,2026-12-29\n"허브, 책상 위",2,2026-12-31\n입구 산세베리아,21,\n'
  assert.equal((await me.upload('/import', csv)).to, '/board')
  const saved = await me.get('/plants.csv')
  assert.equal(saved.text, csv)
  assert.match(saved.headers['content-disposition'], /attachment; filename="plants\.csv"/)
  await me.upload('/import', csv + '고무나무,3,\n')
  assert.match(await me.board(), /화분 1개를 가져왔어요\. 같은 이름으로 등록된 화분 3개는/)
  await me.upload('/import', HEAD + '선인장,30,\n선인장,20,\n') // 파일 안에서는 같은 이름이 둘일 수 있다
  assert.match((await me.get('/plants.csv')).text, /선인장,30,\n선인장,20,\n$/)
})

test('한 줄이라도 틀리거나 200개를 넘으면 하나도 가져오지 않는다', async (t) => {
  const me = (await open(t)).visitor()
  await me.signup('우리 집')
  const wrong = await me.upload('/import', HEAD + '허브,2,\n고무나무,400,\n')
  assert.equal(wrong.code, 422)
  assert.match(wrong.text, /3번째 행: 물을 며칠마다/)
  assert.equal((await me.get('/plants.csv')).text, HEAD)
  await me.post('/plants', { name: '첫 화분', every: '1', last: '' })
  const many = Array.from({ length: 200 }, (_, i) => `화분 ${i},1,\n`).join('')
  assert.equal((await me.upload('/import', HEAD + many)).code, 422)
  assert.equal((await me.get('/plants.csv')).text, HEAD + '첫 화분,1,\n')
  assert.equal((await me.upload('/import', '')).code, 422)
  assert.equal((await me.post('/import', { file: 'x' })).code, 422)
})

test('로그인하지 않고 가져오기를 열면 먼저 할 일을 알린다', async (t) => {
  const me = (await open(t)).visitor()
  assert.match((await me.get('/import')).text, /모둠을 만들면/)
})

test('서버를 다시 켜도 로그인과 화분이 남는다', async (t) => {
  const first = await open(t)
  const me = first.visitor()
  await me.signup('우리 집')
  const again = await open(t, { dir: first.dir })
  const back = again.visitor()
  back.cookie = me.cookie.replace(String(first.port), String(again.port))
  assert.match(await back.board(), /<h1>우리 집/)
})
