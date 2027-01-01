// 대시보드 전체 시험을 묶음으로 나눠 나란히 돌린다(board/parallel-screen-tests). 시험은 test.mjs 그대로이고, 나누는 것도 그 파일의 SHARD 다.
//   node dashboard/tools/test-all.mjs [--groups 4] [--shots <폴더>]
//     --groups N   묶음 수(기본 4). 1 이면 차례대로
//     --each       시험마다 따로 띄운다(함께 도는 수는 --groups). 앞 시험에 기대는 시험이 있는지 볼 때 — 하나라도 있으면 혼자서는 실패한다
//     --shots      사진을 모을 폴더. 주지 않으면 버린다(작업 트리를 고치지 않음)
//   ONLY=<정규식> 은 test.mjs 와 같다.
// 묶음마다 임시 폴더(TMPDIR) · 사진 폴더 · 브라우저를 따로 쓴다. 아래 가운데 하나라도 있으면 끝 코드 1:
//   시험 실패 · 화면 문제 · 묶음이 도중에 죽음 · 10분 넘게 끝난 시험이 없음 · 돌린 시험의 이름과 수가 나누기 전(--list)과 다름.
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync, spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const TEST = process.env.TEST_FILE || path.join(path.dirname(fileURLToPath(import.meta.url)), 'test.mjs') // 바꾸는 것은 이 도구의 시험뿐
const QUIET_MS = +process.env.QUIET_MS || 600000
const argv = process.argv.slice(2)
const val = (k) => (argv.includes(k) ? argv[argv.indexOf(k) + 1] : null)
const want = +(val('--groups') || 4)
if (!Number.isInteger(want) || want < 1) { console.error('--groups 는 1 이상의 정수'); process.exit(2) }
const shots = val('--shots')
const t0 = Date.now()

// 나누기 전의 이름 — 차례대로 돌릴 때와 같은 파일이 같은 차례로 내놓는다
const names = JSON.parse(execFileSync('node', [TEST, '--list'], { maxBuffer: 1 << 26 }).toString().trim().split('\n').pop())
if (!names.length) { console.error('돌릴 시험이 없음'); process.exit(1) }
const shards = argv.includes('--each') ? names.length : Math.min(want, names.length)
// /tmp 를 쓰는 까닭: 브라우저가 TMPDIR 아래에 여는 유닉스 소켓은 경로 길이에 한도가 있다
const RUN = fs.mkdtempSync(path.join(fs.realpathSync('/tmp'), 'cbp-'))
const live = new Set()
function kill(ch) {
  ch.stdin.end() // 묶음이 스스로 브라우저를 닫고 끝난다
  ch.hard = setTimeout(() => { try { process.kill(-ch.pid, 'SIGKILL') } catch (e) { /* 끝남 */ } }, 5000)
}
let stopped = false
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => { stopped = true; live.forEach(kill) })

function group(k) {
  const dir = path.join(RUN, String(k)), file = path.join(dir, 'results.jsonl')
  fs.mkdirSync(path.join(dir, 't'), { recursive: true })
  const read = () => (fs.existsSync(file) ? fs.readFileSync(file, 'utf8').split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l) } catch (e) { return {} } }) : [])
  return new Promise((ok) => {
    const log = fs.openSync(path.join(dir, 'log'), 'w'), began = Date.now()
    const ch = spawn('node', [TEST, '--shots', path.join(dir, 'shots')], { detached: true, stdio: ['pipe', log, log],
      env: { ...process.env, SHARD: `${k}/${shards}`, RESULTS: file, TMPDIR: path.join(dir, 't') } })
    ch.stdin.on('error', () => {})
    live.add(ch)
    let size = 0, moved = Date.now(), hung = false
    const watch = setInterval(() => {
      const n = fs.existsSync(file) ? fs.statSync(file).size : 0
      if (n !== size) { size = n; moved = Date.now() } else if (!hung && Date.now() - moved > QUIET_MS) { hung = true; kill(ch) }
    }, Math.min(5000, QUIET_MS / 4))
    let over = false
    const done = (code, sig) => {
      if (over) return
      over = true
      clearInterval(watch); clearTimeout(ch.hard); live.delete(ch); fs.closeSync(log)
      const rows = read(), end = rows.find((r) => r.end), got = rows.filter((r) => r.name), bad = []
      const mine = names.map((n, i) => [i, n]).filter(([i]) => i % shards === k - 1)
      const left = mine.filter(([i, n]) => got.filter((r) => r.i === i && r.name === n).length !== 1).map(([, n]) => n)
      if (hung) bad.push(`${Math.round(QUIET_MS / 1000)}초 동안 끝난 시험이 없어 멈춤`)
      if (!end) bad.push(`도중에 죽음(${sig || '끝 코드 ' + code})`)
      if (left.length || got.length !== mine.length) bad.push(`맡은 시험 ${mine.length}개 · 돌린 시험 ${got.length}개 — 맞지 않는 이름: ${left.join(' / ') || '없음(더 돌림)'}`)
      if (end && code && !end.problems.length && got.every((r) => r.state === 'ok')) bad.push(`까닭 없이 끝 코드 ${code}`)
      const tail = bad.length ? fs.readFileSync(path.join(dir, 'log'), 'utf8').trim().split('\n').slice(-12).join('\n') : ''
      ok({ k, got, bad, tail, problems: end ? end.problems : [], sec: (Date.now() - began) / 1000, dir })
    }
    ch.on('error', (e) => done(e.message))
    ch.on('exit', done)
  })
}

const out = []
let next = 1
await Promise.all(Array.from({ length: Math.min(want, shards) }, async () => { while (next <= shards && !stopped) out.push(await group(next++)) }))
out.sort((a, b) => a.k - b.k)

const got = out.flatMap((g) => g.got).sort((a, b) => a.i - b.i)
for (const r of got) console.log(`${r.state === 'ok' ? 'ok  ' : 'FAIL'} ${r.name}${r.why ? '\n' + r.why : ''}`)
const problems = out.flatMap((g) => g.problems), broken = out.filter((g) => g.bad.length)
if (problems.length) console.log('PROBLEMS:\n' + problems.join('\n'))
for (const g of broken) console.log(`묶음 ${g.k}/${shards}: ${g.bad.join(' · ')}\n${g.tail}`)
const same = got.length === names.length && got.every((r, i) => r.i === i && r.name === names[i])
if (!same) console.log(`시험 이름이 나누기 전과 다름 — 전 ${names.length}개 · 뒤 ${got.length}개`)
if (stopped) console.log('멈추라는 신호를 받음')
if (shots) {
  fs.mkdirSync(shots, { recursive: true })
  const from = new Map() // 같은 이름을 두 묶음이 찍으면 어느 것이 남는지 정할 수 없으니 알린다
  for (const g of out) {
    const d = path.join(g.dir, 'shots')
    for (const f of fs.existsSync(d) ? fs.readdirSync(d) : []) {
      if (from.has(f)) problems.push(f) && console.log(`사진 이름이 겹침: ${f}(묶음 ${from.get(f)} · ${g.k})`)
      from.set(f, g.k)
      fs.copyFileSync(path.join(d, f), path.join(shots, f))
    }
  }
}
fs.rmSync(RUN, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
const okN = got.filter((r) => r.state === 'ok').length, bad = stopped || !same || broken.length || problems.length || okN !== names.length
if (!argv.includes('--each')) console.log(`묶음마다 걸린 초: ${out.map((g) => Math.round(g.sec)).join(' · ')}`)
console.log(`${okN}/${names.length} ok · 묶음 ${shards} · ${Math.round((Date.now() - t0) / 1000)}초${bad ? ' · 실패' : ''}`)
process.exit(bad ? 1 : 0)
