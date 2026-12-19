// 영상 도구 공용 설정(Node 쪽) — 프로젝트 루트 · .env · video.config.json · 영상 폴더 찾기. rec.mjs · merge-part.mjs 가 쓴다.
// 같은 규칙의 Python 판이 videocfg.py 다(둘을 함께 고친다).
//
// 프로젝트 루트: $CLAUDE_PROJECT_DIR, 없으면 이 폴더에서 위로 올라가 .claude/ 를 가진 첫 폴더.
// 값: 프로세스 환경변수가 먼저, 다음이 <루트>/.env (VIDEO_ENV_FILE 로 바꿀 수 있다). 값은 출력하지 않는다.
// 설정: 이 폴더의 video.config.json (VIDEO_CONFIG 로 바꿀 수 있다). 없으면 기본값만 쓴다 — video.config.example.json 참고.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const TOOLS = path.dirname(fileURLToPath(import.meta.url))

function findRoot() {
  const env = process.env.CLAUDE_PROJECT_DIR
  if (env && fs.existsSync(env)) return path.resolve(env)
  let d = TOOLS
  for (;;) {
    const c = path.join(d, '.claude')
    if (fs.existsSync(c) && fs.statSync(c).isDirectory()) return d
    const up = path.dirname(d)
    if (up === d) return process.cwd()
    d = up
  }
}
export const PROJECT = findRoot()

function parseEnv(file) {
  const out = {}
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const line = raw.trim()
    if (!line || line.startsWith('#')) continue
    const m = line.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/)
    if (!m) continue
    let v = m[2].trim()
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1)
    out[m[1]] = v
  }
  return out
}
let ENV
export const envFile = () => process.env.VIDEO_ENV_FILE || path.join(PROJECT, '.env')
// 값이 비었거나 아직 <자리표시자> 면 없는 것으로 본다
export const unset = (v) => !v || /^<.*>$/.test(String(v).trim())
export function env(name, dflt) {
  if (!unset(process.env[name])) return process.env[name]
  if (ENV === undefined) ENV = fs.existsSync(envFile()) ? parseEnv(envFile()) : {}
  return unset(ENV[name]) ? dflt : ENV[name]
}

let CFG
export function config() {
  if (CFG === undefined) {
    const f = process.env.VIDEO_CONFIG || path.join(TOOLS, 'video.config.json')
    CFG = fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : {}
  }
  return CFG
}
// cfg('rec.web_url', 'http://localhost:3000') — 점으로 나눈 경로, 없으면 기본값
export function cfg(key, dflt) {
  let v = config()
  for (const k of key.split('.')) {
    if (v && typeof v === 'object' && k in v) v = v[k]
    else return dflt
  }
  return v === null || v === '' ? dflt : v
}
export const fromRoot = (p) => (!p ? p : path.isAbsolute(p) ? p : path.resolve(PROJECT, p.replace(/^~(?=\/)/, os.homedir())))

// 영상 폴더들이 있는 곳: VIDEO_DIR 또는 설정 videos_dir (기본 <루트>/demo/product)
export const videosDir = () => fromRoot(process.env.VIDEO_DIR || cfg('videos_dir', 'demo/product'))

// 영상 하나의 폴더: 경로(절대 · ./ · ../ · / 가 든 것)면 그대로, 아니면 <videos_dir>/<slug>,
// 거기 없고 이 도구의 examples/<slug> 가 있으면 그것(예제 hello)
export function videoDir(slug) {
  if (!slug) throw new Error('영상 이름(slug)이나 폴더 경로가 필요합니다')
  if (path.isAbsolute(slug) || slug.startsWith('.') || slug.includes('/')) return path.resolve(slug)
  const d = path.join(videosDir(), slug)
  if (fs.existsSync(d)) return d
  const ex = path.join(TOOLS, 'examples', slug)
  return fs.existsSync(ex) ? ex : d
}
