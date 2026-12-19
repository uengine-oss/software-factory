// 시험 · 사진 도구가 쓰는 Playwright · Mermaid 파일 찾기(이 맥의 경로를 코드에 적지 않는다).
//   Playwright: 환경 변수 PW 또는 PLAYWRIGHT_MJS(…/node_modules/playwright/index.mjs) > 작업 공간 영상 도구의 node_modules
//               (.claude/tools/video — install.sh 가 받음) > 이 대시보드 폴더의 node_modules.
//   Mermaid:    환경 변수 MERMAID_JS(…/mermaid/dist/mermaid.min.js, 11.12.2 — 페이지가 무결성(SRI)을 확인한다) > 위 두 node_modules >
//               없으면 null — 그때 시험은 CDN 에서 그대로 받는다(네트워크 필요).
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const DASH = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const WS = path.dirname(path.dirname(DASH))
const MODS = [path.join(WS, '.claude', 'tools', 'video', 'node_modules'), path.join(DASH, 'node_modules')]

export function playwrightPath () {
  const env = process.env.PW || process.env.PLAYWRIGHT_MJS
  if (env) return env
  for (const m of MODS) { const p = path.join(m, 'playwright', 'index.mjs'); if (fs.existsSync(p)) return p }
  console.error('Playwright 를 찾지 못했어요 — PW=<…/node_modules/playwright/index.mjs> 를 주거나 bash install/install.sh 로 영상 도구를 받으세요.')
  process.exit(2)
}

export function mermaidPath () {
  if (process.env.MERMAID_JS) return process.env.MERMAID_JS
  for (const m of MODS) { const p = path.join(m, 'mermaid', 'dist', 'mermaid.min.js'); if (fs.existsSync(p)) return p }
  return null
}
