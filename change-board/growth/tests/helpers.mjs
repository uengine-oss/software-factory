// 시험이 함께 쓰는 것 — 임시 폴더, 보기 목록, 기록 한 줄, 수집기 켜기, 약속 검사기
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createCollector } from '../collector.mjs'

export const HERE = fileURLToPath(new URL('.', import.meta.url))
export const GROWTH = join(HERE, '..')
export const CONTRACTS = join(GROWTH, '../../templates/company/contracts')
export const PLANS = Object.fromEntries(['service', 'site'].map((app) => [app, join(CONTRACTS, '..', app, 'growth.plan.json')]))
export const plan = (app = 'service') => JSON.parse(readFileSync(PLANS[app], 'utf8'))

export const ORIGIN = 'http://127.0.0.1:4330'
export const who = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`
export const row = (type, n, more = {}) => ({ v: 1, type, visitor: who(n), app: 'service', at: 0, ...(type === 'forget' ? {} : { page: 'signup', width: 'desktop' }), ...more })
export const saw = (n, variant) => row('exposure', n, { experiment: 'signup-steps', variant })
export const done = (n) => row('goal', n, { goal: 'signup-done' })

export function folder(t) {
  const dir = mkdtempSync(join(tmpdir(), 'growth-test-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  return dir
}

/** 수집기를 빈 번호로 켠다. send 는 본문을 그대로 보내고 답의 번호를 돌려준다. */
export async function collect(t, { clock, plans = { service: plan(), site: plan('site') } } = {}) {
  const state = folder(t)
  const apps = { service: { plan: () => plans.service, origins: [ORIGIN] }, site: { plan: () => plans.site, origins: ['http://127.0.0.1:4340'] } }
  const server = createCollector({ state, apps, clock })
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok))
  t.after(() => { server.closeAllConnections(); server.close() })
  const url = `http://127.0.0.1:${server.address().port}`
  const send = async (body, { origin = ORIGIN, method = 'POST', path = '/collect' } = {}) =>
    (await fetch(url + path, { method, headers: origin ? { origin } : {}, body: typeof body === 'string' || body === undefined ? body : JSON.stringify(body) })).status
  return { state, url, send }
}

/** 상태 폴더에 있는 모든 파일의 글 — 남으면 안 되는 것을 찾을 때. */
export const everything = (state) => readdirSync(state, { recursive: true, withFileTypes: true }).filter((f) => f.isFile()).map((f) => f.name + '\n' + readFileSync(join(f.parentPath ?? f.path, f.name), 'utf8')).join('\n')

/** 공장의 약속 검사기(check.py)로 본다. 틀리면 던진다. */
const PYTHON = process.platform === 'win32' ? 'python' : 'python3'
export function checkContract(dir, name, values) {
  const file = join(dir, name)
  writeFileSync(file, name.endsWith('.jsonl') ? values.map((v) => JSON.stringify(v) + '\n').join('') : JSON.stringify(values))
  return execFileSync(PYTHON, [join(CONTRACTS, 'check.py'), file], { encoding: 'utf8', env: { ...process.env, PYTHONUTF8: '1' } })
}
